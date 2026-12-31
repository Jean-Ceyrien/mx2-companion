"""Native MX2 input adapter and LED policy; no direct device operations.

Wire identities/packing are recovered; visual color policy is this bridge's design.
"""
from decode_mx2 import Decoder
import mx2_light_show
from mx2_led_colors import active_overrides

PALETTE = {'red': 1, 'orange': 3, 'yellow': 5, 'green': 7, 'cyan': 9,
           'blue': 11, 'purple': 14, 'magenta': 15, 'white': 18}
# Colorful option (scheme by cslacks, GitHub issue 3). Hues 2, 4 and 13 sit between named ones.
HOTCUE_COLORS = (1, 2, 11, 4, 7, 15, 9, 13)
# djay Pro 6.0.1 RGB swatch order, as matched on the native bridge.
DJAY_HOTCUE_PALETTE = (1, 3, 11, 4, 7, 15, 9, 12, 10, 14, 8, 9, 5, 2, 1, 16)
DJAY_HOTCUE_ACTIVE = range(64, 80)
DJAY_HOTCUE_DIMMED = range(80, 96)
DJAY_HOTCUE_WHITE_ACTIVE = 96
DJAY_HOTCUE_WHITE_DIMMED = 97
COLORFUL = {'fx.buttons.1': 15, 'fx.buttons.2': 9, 'fx.buttons.3': 7, 'fx.buttons.4': 1,
            'flux': 1, 'reverse': 1, 'mode.turntable': 2, 'mode.jogwheel': 2, 'sync': 2,
            'master': 7, 'key_lock': 11, 'shift': 18, 'browse.favorite': 4, 'browse.add_to_list': 4,
            'browse.preview': 4, 'browse.view': 4, 'mixer.channel_fx.fx1': 2,
            'mixer.channel_fx.fx2': 2, 'mixer.channel_fx.fx3': 2, 'mixer.channel_fx.fx4': 2,
            'mixer.channel_fx.filter': 15, 'mixer.channels.1.channel_fx.on': 4,
            'mixer.channels.2.channel_fx.on': 4}
# Traktor colors: Traktor Pro 4 qml/CSI/MX2 (MX2Deck, MX2Channel, MX2KeyControl) and Common/ChannelFX. Traktor gives
# PLAY and MIC no color in QML; blue matches the controller under Traktor (user photo, 2026-12-03).
TRAKTOR = {'play': 11, 'cue': 11, 'flux': 1, 'reverse': 1, 'sync': 11, 'master': 11, 'key_lock': 11,
           'mode.turntable': 11, 'mode.jogwheel': 11, 'hotcues': 11, 'stems': 11, 'flux_loop': 11, 'pattern': 11,
           'fx.buttons.1': 3, 'fx.buttons.2': 3, 'fx.buttons.3': 3, 'fx.buttons.4': 3,
           'browse.favorite': 11, 'browse.add_to_list': 11, 'browse.preview': 11, 'browse.view': 11,
           'mixer.channel_fx.filter': 3, 'mixer.channel_fx.fx1': 1, 'mixer.channel_fx.fx2': 7,
           'mixer.channel_fx.fx3': 11, 'mixer.channel_fx.fx4': 5, 'mixer.mic': 11,
           'mixer.channels.1.cue': 11, 'mixer.channels.2.cue': 11,
           'mixer.channels.1.deck_fx_assign.1': 3, 'mixer.channels.1.deck_fx_assign.2': 3,
           'mixer.channels.2.deck_fx_assign.1': 3, 'mixer.channels.2.deck_fx_assign.2': 3}
TRAKTOR_CHANNEL_FX = {4: 3, 0: 1, 1: 7, 2: 11, 3: 5}  # The ON buttons take the selected FX's color (filter, FX1-4).
RING_METER = (PALETTE['blue'], PALETTE['green'], PALETTE['yellow'], PALETTE['red'])  # Low to high.
IDLE_SECONDS = 600


class NativeInput:
    def __init__(self, profile):
        self.profile = profile['controls']
        self.decoder = Decoder(initial=True)
        self.last_analog = {}

    def reset(self):
        self.decoder = Decoder(initial=True)
        self.last_analog.clear()

    def feed(self, row):
        output = []
        for event in self.decoder.decode(row):
            if event.get('event') != 'control' or event.get('mapping_evidence') != 'static_descriptor':
                continue
            if event['initial']:
                if event['kind'] == 'analog':
                    self.last_analog[event['control']] = self.quantize(event['control'], event['raw'])
                continue  # Baseline must not start playback, load a track or jump gains.
            name = event['control']
            c = self.profile[name]
            family, ch, number = c['family'], c['channel'], c['number']
            if event['kind'] == 'button':
                output.append((0x90 | ch if event['raw'] else 0x80 | ch, [number, 127 if event['raw'] else 0]))
            elif event['kind'] == 'analog':
                value = self.quantize(name, event['raw'])
                if self.last_analog.get(name) != value:
                    self.last_analog[name] = value
                    output.append((family | ch, [number, value]))
            elif event['kind'] in ('encoder', 'jog'):
                delta = event.get('delta', 0)
                # Keep accumulated displacement, including fast moves >63ticks/frame.
                while delta:
                    step = max(-63, min(63, delta))
                    output.append((family | ch, [number, 64 + step]))
                    delta -= step
        return output

    def quantize(self, name, raw):
        c = self.profile[name]
        raw = max(0, min(4095, raw))
        # Router then normalizes the measured MIDI range; don't normalize twice.
        return round(c['min'] + raw * (c['max'] - c['min']) / 4095)


class NativeLEDs:
    def __init__(self, profile, native_map):
        self.buttons = []
        for item in native_map['buttons'].values():
            if 'ledId' in item:
                c = profile['controls'][item['name']]
                self.buttons.append((item['ledId'], c['channel'], c['number'], item['name']))
        self.pad_leds = {(channel, number - 20): led for led, channel, number, name in self.buttons if '.pads.' in name}
        self.color_overrides = {}
        self.synced_pads = set()
        self.meters = [0, 0]
        self.end_warning = [False, False]
        self.level = 2  # Lit brightness (low two bits); idle pads stay at 0.
        self.colorful = False
        self.traktor = False
        self.hotcue_sync = False
        self.ring_meter = False
        self.idle_show = False
        self.peak_led = False
        self.peak_until = 0.0
        self.showing = False
        self.last_activity = (None, 0.0)  # (router.activity, time it last changed)
        self.show_mode = 0  # 0 = shuffle
        self.show_time_offset = 0.0
        self.previous_show_frame = None
        self.show_mode_preference = None
        self.idle_seconds = IDLE_SECONDS
        self.spots = mx2_light_show.layout(self.buttons)

    def apply_options(self, options):
        self.level = options.get('led_brightness', 2)
        self.colorful = options.get('led_colors') == 'colorful'
        self.traktor = options.get('led_colors') == 'traktor'
        # Pads managed by djay: djay sends every mode's pad colors in the hot cue palette.
        self.hotcue_sync = options.get('hotcue_sync') == 'on' or options.get('pad_engine', 'companion') != 'companion'
        self.ring_meter = options.get('jog_ring') == 'meter'
        self.idle_show = options.get('idle_show') == 'on'
        self.show_mode = options.get('show_mode', 0)
        self.idle_seconds = 60 * options.get('idle_minutes', IDLE_SECONDS // 60)
        self.peak_led = options.get('peak_led') == 'on'

    def feedback(self, status, data):
        if len(data) != 2 or status & 15 != 14:
            return
        number, value = data
        if status & 240 == 0xb0 and number in (0, 1):
            self.meters[number] = value
        if status & 240 in (0x80, 0x90) and number in (2, 3):
            self.end_warning[number - 2] = status & 240 == 0x90 and value > 0

    @staticmethod
    def color(enum, lit=True, level=2):
        return enum * 4 + (level if lit else 0)

    def hotcue_color(self, value):
        if value in DJAY_HOTCUE_ACTIVE:
            return self.color(DJAY_HOTCUE_PALETTE[value - DJAY_HOTCUE_ACTIVE.start], True, self.level)
        if value in DJAY_HOTCUE_DIMMED:
            return self.color(DJAY_HOTCUE_PALETTE[value - DJAY_HOTCUE_DIMMED.start], False)
        if value in (DJAY_HOTCUE_WHITE_ACTIVE, DJAY_HOTCUE_WHITE_DIMMED):
            return self.color(PALETTE['white'], value == DJAY_HOTCUE_WHITE_ACTIVE, self.level)
        return None

    @staticmethod
    def ring_count(value):
        value = max(0, min(127, value))
        return 0 if value == 0 else 1 + sum(value / 127 >= i / 4 for i in range(1, 4))

    @staticmethod
    def meter_count(value):
        value = max(0, min(127, value))
        return 0 if value == 0 else 1 + sum(value / 127 >= i / 9 for i in range(1, 9))

    def light_show(self, router, now):
        """Idle light show: True while it plays. Any press or move ends it; the input still reaches djay."""
        if router.activity != self.last_activity[0]:
            self.last_activity = (router.activity, now)
            self.showing = False
        since = self.last_activity[1]
        if router.show_requested:
            router.show_requested = False
            self.showing = self.idle_show
        elif self.idle_show and now - since >= self.idle_seconds:
            self.showing = True
        self.showing = self.showing and self.idle_show
        router.show_active = self.showing
        if not self.showing:
            router.live_show_mode = router.active_show_mode = None
            self.show_mode_preference = None
            self.show_time_offset = 0.0
            self.previous_show_frame = None
            router.show_jog_ticks[:] = [0, 0]
            router.show_jog_touch[:] = [False, False]
            router.show_jog_reach[:] = [0.0, 0.0]
        return self.showing

    def show_frame(self, now, router=None):
        if router is not None and self.show_mode != self.show_mode_preference:
            if self.show_mode_preference is not None:
                router.live_show_mode = None
            self.show_mode_preference = self.show_mode
        mode = self.show_mode if router is None or router.live_show_mode is None else router.live_show_mode
        payload = [0] * 105
        palette = mx2_light_show.RAINBOW
        elapsed = 0.0 if self.previous_show_frame is None else max(0.0, now - self.previous_show_frame)
        if router is not None and router.interactive_show:
            self.show_time_offset += elapsed * (router.show_speed - 1)
        self.previous_show_frame = now
        show_time = now + self.show_time_offset
        pattern = mx2_light_show.mode_at(mode, show_time)
        if router is not None:
            if router.jog_show_reset in ('both', 'change') and pattern != router.active_show_mode:
                router.show_jog_ticks[:] = [0, 0]
                router.show_jog_touch[:] = [False, False]
            if router.jog_show_reset in ('both', 'idle'):
                for deck, last in enumerate(router.last_show_jog):
                    if now - last >= 2.0:
                        router.show_jog_ticks[deck] = 0
                        router.show_jog_touch[deck] = False
            router.active_show_mode = pattern
        reach = None
        if router is not None and router.interactive_show:
            router.show_jog_reach[:] = [max(0.0, value - elapsed * 0.9) for value in router.show_jog_reach]
            reach = router.show_jog_reach if any(router.show_jog_reach) else None
        for led, pixel in mx2_light_show.frame(pattern, show_time, self.spots, reach).items():
            if router is not None and router.interactive_show and 74 <= led < 86 and pattern != 22:  # Ripple uses the jogs.
                deck, position = divmod(led - 74, 6)
                offset = router.show_jog_ticks[deck] // 4
                if offset or router.show_jog_touch[deck]:
                    distance = (position - offset) % 6
                    fixed = router.jog_colors[deck]
                    color = fixed or mx2_light_show.RAINBOW[(offset + 3 * deck) % 8]
                    pixel = ((color, distance == 0) + ((True,) if fixed else ())) if distance < 3 else None
            if pixel:
                color, bright = pixel[:2]
                fixed = len(pixel) > 2  # A chosen jog color ignores the palette knob.
                if router is not None and router.interactive_show and router.show_palette and color in palette and not fixed:
                    color = palette[(palette.index(color) + router.show_palette) % len(palette)]
                if router is not None and router.interactive_show and router.show_brightness != 1:
                    bright = router.show_brightness == 2
                level = self.level if bright else 0
                payload[led] = 124 + level if led >= 87 else self.color(color, True, level)  # Meters are white.
        return payload

    def apply_color_overrides(self, payload, router):
        for led, spec in active_overrides(self.color_overrides, router.shift, router.pad_mode).items():
            if led in self.synced_pads:
                continue
            if 74 <= led < 86:
                deck, position = divmod(led - 74, 6)
                if self.end_warning[deck] or router.feedback_cache.get((deck, 32), 0):
                    continue
                if self.side_meter(router) and position not in (0, 5):
                    continue
            if led == 86 and (not self.peak_led or not payload[led]):
                continue
            mode = spec['mode']
            if 74 <= led < 86 and router.under_level == -1 and not payload[led]:
                continue
            if mode == 'off':
                payload[led] = 0
            elif mode != 'auto' or payload[led]:
                normal_level = self.level if led < 74 or led == 86 or router.under_level is None else router.under_level
                brightness = {'dim': 0, 'bright': max(0, normal_level), 'auto': payload[led] & 3}[mode]
                payload[led] = self.color(spec['color'], True, brightness)

    def side_meter(self, router):
        return self.ring_meter if router.under_solid is None else not router.under_solid

    def pad_light(self, router, deck, pad):
        """A pad's (color, lit, color chosen by djay) from djay's last message for the deck's current bank."""
        bank = router.pad_mode[deck]
        if self.hotcue_sync and (bank == 0 or router.djay_pads):
            value = router.feedback_cache.get((6 + deck, bank * 16 + pad), 0)
            synced = self.hotcue_color(value)
            if synced is not None:
                return synced >> 2, value in DJAY_HOTCUE_ACTIVE or value == DJAY_HOTCUE_WHITE_ACTIVE, True
        color = (PALETTE['blue'], (PALETTE['purple'], PALETTE['cyan'], PALETTE['green'], PALETTE['red'])[pad % 4],
                 PALETTE['orange'], PALETTE['green'])[bank]
        if router.djay_pads and bank:
            color = PALETTE['red']  # Effects.
        if self.colorful and bank == 0:
            color = HOTCUE_COLORS[pad]
        return color, router.last_led.get((deck, 20 + pad), 0) > 0, False

    def cue_colors(self, router):
        """Per deck, the LED color djay gives each cue on its Hot Cues pads, lit or dimmed; None where there is no cue."""
        colors = [[self.hotcue_color(router.feedback_cache.get((6 + deck, pad), 0)) for pad in range(8)] for deck in range(2)]
        return [[None if color is None else color >> 2 for color in deck] for deck in colors]

    def pad_lights(self, router):
        """[color, lit] per deck and pad for the overlay, with the user's own LED colors. No light show, no dimming."""
        overrides = active_overrides(self.color_overrides, router.shift, router.pad_mode)
        decks = [[], []]
        for deck in range(2):
            for pad in range(8):
                color, lit, synced = self.pad_light(router, deck, pad)
                spec = None if synced else overrides.get(self.pad_leds.get((deck, pad)))
                if spec and spec['mode'] == 'off':
                    lit = False
                elif spec:
                    color, lit = spec['color'], lit or spec['mode'] == 'bright'
                decks[deck].append([color, lit])
        return decks

    def render(self, router, now):
        if router.pad_game.active:
            router.show_active = self.showing = False
            router.active_show_mode = None
            self.last_activity = (router.activity, now)
            self.show_time_offset = 0.0
            self.previous_show_frame = None
            payload = [0] * 105
            for led, color in router.pad_game.lights(now).items():
                payload[led] = self.color(color, True, self.level)
            return payload
        if self.light_show(router, now):
            return self.show_frame(now, router)
        payload = [0] * 105
        self.synced_pads.clear()
        for led_id, channel, number, name in self.buttons:
            lit = router.last_led.get((channel, number), 0) > 0
            if name.endswith(('.browse.favorite', '.browse.add_to_list',
                              '.browse.preview', '.browse.view')):
                lit = True
            color = PALETTE['blue']
            if name.endswith('.play'):
                color = PALETTE['green']
            elif name.endswith('.cue'):
                color = PALETTE['orange'] if channel < 2 else PALETTE['blue']
            elif '.pads.' in name:
                color, lit, synced = self.pad_light(router, channel, number - 20)
                if synced:
                    self.synced_pads.add(led_id)
                # Preserve assignment color dimly when idle; press/state brightens it. When dimmed,
                # lit level 1 looks like idle level 0, so idle pads switch to neutral white instead.
                elif not lit and self.level == 1:
                    color = PALETTE['white']
                payload[led_id] = self.color(color, lit, self.level)
                continue
            elif name.endswith('.stems'):
                color = PALETTE['purple']
            elif name.endswith('.pattern'):
                color = PALETTE['orange']
            elif name.endswith('.flux_loop'):
                color = PALETTE['green']
            key = name if name.startswith('mixer.') else name.split('.', 1)[1]
            if self.colorful and key in COLORFUL:
                color = COLORFUL[key]
            if self.traktor:
                color = TRAKTOR_CHANNEL_FX[router.fx_mode] if key.endswith('.channel_fx.on') else TRAKTOR.get(key, color)
            if router.stems_eq and router.fx_mode == 3 and key.endswith('.channel_fx.on'):
                color = PALETTE['red']
            # Like Traktor, unlit buttons glow dimly in their color. With Dimmed LEDs, lit (level 1) and dim (0)
            # look alike, so unlit buttons stay dark there.
            payload[led_id] = self.color(color, True, self.level) if lit else self.color(color, False) if self.level > 1 else 0
        meter = self.side_meter(router)
        side_level = self.level if router.under_level is None else router.under_level
        for deck in (0, 1):
            looping = router.feedback_cache.get((deck, 32), 0) > 0
            # Design priority: active loop green; app end-warning red blinking; else blue.
            color = PALETTE['green'] if looping else PALETTE['red'] if self.end_warning[deck] else PALETTE['blue']
            visible = looping or not self.end_warning[deck] or int(now * 4) % 2 == 0
            base = 74 + deck * 6
            # Meter option: only the two corner LEDs carry the status; the middle four show the level.
            for led_id in (base, base + 5) if meter else range(base, base + 6):
                level = self.level if looping or self.end_warning[deck] else side_level
                payload[led_id] = self.color(color, True, level) if visible and level >= 0 else 0
            if meter:
                lit = self.ring_count(self.meters[deck])
                for step in range(4):
                    payload[base + 4 - step] = self.color(RING_METER[step], True, max(0, side_level)) if step < lit else 0
            count = self.meter_count(self.meters[deck])
            for segment in range(9):
                payload[87 + deck * 9 + segment] = 124 + self.level if segment < count else 0
        if self.peak_led:
            if max(self.meters) >= 118:
                self.peak_until = now + 0.25
            if now < self.peak_until:
                payload[86] = self.color(PALETTE['red'], True, self.level)
        self.apply_color_overrides(payload, router)
        return payload
