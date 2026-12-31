#!/usr/bin/env python3
"""MX2 native HID -> existing djay virtual MIDI mapping, with native RGB feedback."""
from mx2_runtime_lock import acquire_lock
from collections import deque
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import threading
import time

from mx2_bridge import ROOT, Router
from mx2_native import NativeInput, NativeLEDs
import mx2_led_colors
import mx2_options
import mx2_overlay
from mx2_pad_game import BOARD as GAME_BOARD, DIFFICULTIES, MODES as GAME_MODES, record_scores, valid_name
from summarize_midi import Stream


LOG_LIMIT = 20 * 1024 * 1024  # The live log rotates past 20 MB.

# The transports stamp each event with the system uptime clock (Swift DispatchTime, or Python monotonic_ns).
clock_ns = (lambda: time.clock_gettime_ns(time.CLOCK_UPTIME_RAW)) if sys.platform == 'darwin' else time.monotonic_ns


def timing_summary(samples):
    """Help page: typical (median), slow (95th percentile) and worst times in ms, from the newest samples."""
    ordered = sorted(samples)
    if not ordered:
        return None
    return {'typical': round(ordered[len(ordered) // 2], 2), 'slow': round(ordered[int(len(ordered) * 0.95)], 2),
            'worst': round(ordered[-1], 2), 'samples': len(ordered)}


def write_status(path, state):
    """Keep the previous snapshot when a Windows reader blocks atomic replacement."""
    temporary = path.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(state, indent=2) + '\n')
    try:
        temporary.replace(path)
    except PermissionError as error:
        if getattr(error, 'winerror', None) not in (5, 32, 33):
            raise
        return False
    return True


def main(resource_root=None, state_root=None, transport_command=None, feedback_decode=None):
    resources = Path(resource_root) if resource_root else ROOT
    state_dir = Path(state_root) if state_root else ROOT / 'evidence'
    state_dir.mkdir(parents=True, exist_ok=True)
    lock = (state_dir / 'bridge.lock').open('a+')
    try:
        acquire_lock(lock)
    except BlockingIOError:
        lock.close()
        print('An MX2 bridge is already running. Stop it before starting another one.', file=sys.stderr)
        return 2
    lock.seek(0); lock.truncate(); lock.write(str(os.getpid())); lock.flush()
    try:
        profile = json.loads((resources / 'evidence/midi-profile.json').read_text())
        router = Router(profile, native=True)
        adapter = NativeInput(profile)
        leds = NativeLEDs(profile, json.loads((resources / 'evidence/native-protocol-map.json').read_text()))
        router.led_policy = leds
        router.game_buttons = {(channel, number): led for led, channel, number, _ in leds.buttons
                               if led in GAME_BOARD}
        proc = subprocess.Popen(transport_command or [str(resources / 'tools/mx2-native-transport')], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, text=True, bufsize=1,
                                **({'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}))
    except BaseException:
        lock.close()
        raise
    feedback = Stream()
    state_lock = threading.RLock()
    send_lock = threading.RLock()
    log_lock = threading.RLock()
    stopping = threading.Event()
    ready = False
    failure = None
    connected = False
    initialized = False
    last_hid = None
    last_hid_report = None
    frame_count = 0
    input_ms = deque(maxlen=256)  # MX2 report read by the transport -> MIDI handed to the transport for djay.
    djay_ms = deque(maxlen=64)  # Button press sent to djay -> djay's next note back (its LED answer).
    press_sent_ns = None
    last_feedback = None
    started = time.monotonic()
    log_path = state_dir / 'native-bridge-live.jsonl'
    log = log_path.open('a')
    status_path = state_dir / 'bridge-status.json'
    options_path = state_dir / 'options.json'
    game_request = state_dir / 'pad-game.request'
    claimed_game_request = state_dir / 'pad-game.claimed'
    learn_request = state_dir / 'led-learn.request'
    show_request = state_dir / 'show.request'
    colors_path = state_dir / mx2_led_colors.FILENAME
    show_tuning_path = state_dir / 'light-show-tuning.json'
    try:
        speed, palette, *rest = json.loads(show_tuning_path.read_text())
        brightness = rest[0] if rest else 1  # Older files hold speed and palette only.
        if (type(speed) in (int, float) and 0.35 <= speed <= 3.0 and type(palette) is int and 0 <= palette < 8
                and type(brightness) is int and 0 <= brightness <= 2):
            router.show_speed, router.show_palette, router.show_brightness = speed, palette, brightness
    except (OSError, ValueError, TypeError):
        pass
    options = mx2_options.load(options_path)
    leds.apply_options(options)
    router.apply_options(options)

    def record(row):
        nonlocal log
        with log_lock:
            log.write(json.dumps(row, separators=(',', ':')) + '\n'); log.flush()
            if log.tell() > LOG_LIMIT:  # Keep the newest LOG_LIMIT bytes and one older file.
                log.close()
                log_path.replace(log_path.with_suffix('.old.jsonl'))
                log = log_path.open('a')

    router.pickup.log = record  # Pickup engage/retarget events, to diagnose jumps.

    def send(messages):
        nonlocal press_sent_ns
        with send_lock:
            if proc.stdin.closed or proc.poll() is not None:
                return
            for target, data in messages:
                if target == 'hardware':
                    continue  # Native LED images replace raw MIDI LED sends.
                proc.stdin.write(json.dumps({'to': target, 'bytes': data}) + '\n')
                if target == 'virtual' and data[0] & 240 == 0x90 and data[2]:
                    press_sent_ns = clock_ns()
                if target == 'virtual' and data[0] & 240 != 0xb0:
                    record({'event': 'route', 'to': target, 'bytes': data, 'unix_time': time.time()})
            proc.stdin.flush()

    def publish(running):
        with state_lock:
            age = None if last_hid is None else round(time.monotonic() - last_hid, 3)
            state = dict(router.snapshot(), running=running, ready=ready, error=failure, mode='native',
                         pid=os.getpid(), transport_pid=proc.pid, virtual_endpoint='MX2 for djay',
                         updated_unix_time=time.time(), hid_connected=connected,
                         last_hid_age_seconds=age, native_mode_confirmed=age is not None and age < 2,
                         hid_frames=frame_count, decode_errors=adapter.decoder.errors,
                         meter_levels=list(leds.meters), end_warning=list(leds.end_warning),
                         side_meter=leds.side_meter(router), live_show_mode=router.active_show_mode,
                         timing={'input': timing_summary(input_ms), 'djay': timing_summary(djay_ms),
                                 'feedback_age_seconds': None if last_feedback is None else round(time.monotonic() - last_feedback, 1)})
        return write_status(status_path, state)

    def apply_game_request(now):
        try:
            game_request.replace(claimed_game_request)
        except OSError:
            return
        try:
            command = json.loads(claimed_game_request.read_text())
        except (OSError, ValueError):
            return
        finally:
            claimed_game_request.unlink(missing_ok=True)
        if not isinstance(command, dict) or command.get('pid') != os.getpid():
            return
        action = command.get('action')
        if action == 'stop':
            router.pad_game.stop()
        elif action in ('start', 'arm') and ready and connected:
            mode, difficulty, name = (command.get(key) for key in ('mode', 'difficulty', 'player'))
            if (isinstance(mode, str) and mode in GAME_MODES
                    and isinstance(difficulty, str) and difficulty in DIFFICULTIES and valid_name(name)):
                send(router.panic())
                router.pad_game.arm(mode, difficulty, name.strip())
                if action == 'start':
                    router.pad_game.start(now)

    def apply_learn_request():
        try:
            command = json.loads(learn_request.read_text())
            learn_request.unlink()
        except (OSError, ValueError):
            return
        if isinstance(command, dict) and command.get('pid') == os.getpid() and type(command.get('seconds')) in (int, float):
            router.learn(command['seconds'])

    def apply_show_request():
        """Light show page: Play asks for the show like SHIFT + MIC; Stop counts as a touch on the MX2."""
        try:
            command = json.loads(show_request.read_text())
            show_request.unlink()
        except (OSError, ValueError):
            return
        if isinstance(command, dict) and command.get('pid') == os.getpid() and type(command.get('play')) is bool:
            if command['play']:
                router.show_requested = True
            else:
                router.activity += 1

    def save_game_results():
        with state_lock:
            results = list(router.pad_game.results)
        if results:
            try:
                record_scores(state_dir, results)
            except sqlite3.Error:
                return
            with state_lock:
                del router.pad_game.results[:len(results)]

    def lights_and_health():
        nonlocal options
        previous = None; last_sent = 0; last_status = 0; warned = False; options_stamp = None
        colors_stamp = None
        saved_tuning = (router.show_speed, router.show_palette, router.show_brightness)
        last_tuning_write = 0
        previous_controls = None
        status_blocked = False
        last_error = None
        while not stopping.wait(0.05):
            request = state_dir / 'stop.request'
            try:
                if request.exists() and request.read_text().strip() == str(os.getpid()):
                    request.unlink()
                    stop()
                    return
            except OSError:
                pass
            now = time.monotonic()
            try:
                with state_lock:
                    apply_game_request(now)
                    apply_learn_request()
                    apply_show_request()
                    image = leds.render(router, now)
                    game = router.pad_game
                    controls = (json.dumps(router.pads_surface()), router.active_show_mode, leds.side_meter(router), game.phase,
                                game.remaining, game.event_number, tuple(game.lit))
                    tuning = (router.show_speed, router.show_palette, router.show_brightness)
                    can_send = ready and connected
                    silent = now - started > 3 and (last_hid is None or now - last_hid > 2)
                if can_send and (image != previous or now - last_sent > 1):
                    send([('hid-leds', image)])
                    previous = image; last_sent = now
                try:
                    stamp = options_path.stat().st_mtime_ns
                except OSError:
                    stamp = None
                if stamp != options_stamp:  # Companion changes apply on the next frame.
                    options_stamp = stamp
                    options = mx2_options.load(options_path)
                    with state_lock:
                        leds.apply_options(options)
                        router.apply_options(options)  # Native LEDs read last_led.
                with state_lock:
                    jog_colors = tuple(router.jog_color_names)
                if jog_colors != (options['jog_color_left'], options['jog_color_right']):  # Chosen with BROWSE.
                    for side, name in zip(('left', 'right'), jog_colors):
                        options = mx2_options.save(options_path, f'jog_color_{side}', name)
                try:
                    stamp = colors_path.stat().st_mtime_ns
                except OSError:
                    stamp = None
                if stamp != colors_stamp:
                    colors_stamp = stamp
                    colors = mx2_led_colors.load(colors_path)['overrides']
                    with state_lock:
                        leds.color_overrides = colors
                if tuning != saved_tuning and now - last_tuning_write > 0.5:
                    last_tuning_write = now
                    try:
                        temporary = show_tuning_path.with_suffix('.tmp')
                        temporary.write_text(json.dumps(tuning))
                        temporary.replace(show_tuning_path)
                        saved_tuning = tuning
                    except OSError:
                        pass
                save_game_results()
                if controls != previous_controls or now - last_status > (0.25 if router.pad_game.active else 1.0):
                    previous_controls = controls
                    written = publish(True)
                    if not written and not status_blocked:
                        record({'event': 'status_write_deferred'})
                    status_blocked = not written
                    last_status = now
                    if silent and not warned:
                        print('No HID input: MX2 must be in native mode (press both SHIFT buttons together once to switch mode).', flush=True)
                    if warned and not silent:
                        print('MX2 HID input received: native mode confirmed.', flush=True)
                    warned = silent
            except Exception as error:  # One bad frame must not stop the LEDs, the status or stop.request.
                if stopping.is_set():
                    return
                message = f'{type(error).__name__}: {error}'
                if message != last_error:
                    record({'event': 'background_error', 'message': message})
                    last_error = message
                stopping.wait(0.5)

    def restore_cache():
        for (channel, number), value in list(router.feedback_cache.items()):
            router.feedback(0x90 | channel, [number, value])
        router.refresh_modes()

    def stop(signum=None, frame=None):
        if stopping.is_set():
            return
        stopping.set()
        def bound_shutdown():
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
        threading.Thread(target=bound_shutdown, daemon=True).start()
        try:
            with state_lock:
                send(router.panic() + router.reset_jogs())
        except (OSError, ValueError):
            pass
        try:
            with send_lock:
                if not proc.stdin.closed:
                    proc.stdin.close()
        except (OSError, ValueError):
            pass

    signal.signal(signal.SIGINT, stop); signal.signal(signal.SIGTERM, stop)
    record({'event': 'native_bridge_start', 'unix_time': time.time(), 'pid': os.getpid()})
    worker = threading.Thread(target=lights_and_health, daemon=True); worker.start()
    threading.Thread(target=mx2_overlay.run_reader, daemon=True,
                     args=(mx2_overlay.PressReader(state_dir / mx2_overlay.REQUEST), stopping, state_lock, router, send)).start()
    try:
        for line in proc.stdout:
            row = json.loads(line); event = row.get('event')
            with state_lock:
                if event == 'hid_input' and not stopping.is_set():
                    frame_count += 1; last_hid_report = row.get('report_id')
                    messages = adapter.feed(row)
                    try:
                        report = bytes.fromhex(row.get('bytes_hex', ''))
                        live = (not row.get('seed') and row.get('status', 0) == 0
                                and len(report) == {1: 15, 2: 53, 3: 20}.get(last_hid_report)
                                and row.get('count', len(report)) == len(report)
                                and report[0] == last_hid_report)
                    except (ValueError, TypeError):
                        live = False
                    if live:
                        last_hid = time.monotonic()
                    for status, data in messages:
                        send(router.input(status, data))
                    if live and messages and type(row.get('monotonic_ns')) is int:
                        input_ms.append((clock_ns() - row['monotonic_ns']) / 1e6)
                    if messages or row.get('seed') or row.get('status'):
                        record(row)
                elif event == 'feedback' and not stopping.is_set():
                    last_feedback = time.monotonic()
                    note = row.get('bytes') and row['bytes'][0] & 240 in (0x80, 0x90)
                    if note and press_sent_ns is not None and type(row.get('monotonic_ns')) is int:
                        elapsed = (row['monotonic_ns'] - press_sent_ns) / 1e6
                        if 0 <= elapsed < 500:
                            djay_ms.append(elapsed)
                        press_sent_ns = None
                    if not initialized:
                        send(router.reset_jogs()); initialized = True
                    for status, data in feedback.feed(row['bytes']):
                        decoded = feedback_decode(status, data) if feedback_decode else (status, data)
                        if decoded is not None:
                            mapped_status, mapped_data = decoded
                            leds.feedback(mapped_status, mapped_data)
                            router.feedback(mapped_status, mapped_data)
                    if any(data[0] & 240 != 0xb0 for data in [row['bytes']] if data):
                        record(row)
                elif event in ('hid_connected', 'hid_removed', 'hardware_unavailable', 'ready_native', 'seed_status', 'error', 'stopped'):
                    record(row); print(json.dumps(row), flush=True)
                    if event == 'error' and row.get('operation') == 'transport':
                        failure = row.get('message')
                    if event == 'hid_connected':
                        connected = True; adapter.reset(); last_hid = None
                        if ready:
                            send(router.panic() + router.reset_jogs()); restore_cache()
                    elif event in ('hid_removed', 'hardware_unavailable'):
                        connected = False; last_hid = None; adapter.reset()
                        send(router.panic())
                    elif event == 'ready_native':
                        ready = True; restore_cache(); send(router.reset_jogs())
                elif event == 'hid_led_status' and row.get('status') != 0:
                    record(row); print(json.dumps(row), flush=True)
        code = proc.wait()
        record({'event': 'native_bridge_exit', 'code': code, **router.snapshot()})
        return code
    finally:
        stop(); worker.join(timeout=2)
        save_game_results()
        if proc.poll() is None:
            try: proc.wait(timeout=3)
            except subprocess.TimeoutExpired: proc.terminate()
        publish(False); log.close()
        proc.stdout.close()
        lock.close()


if __name__ == '__main__':
    sys.exit(main())
