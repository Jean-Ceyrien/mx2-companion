"""Pad Memory rules and local rankings, independent of the djay mapping."""

from collections import deque
from contextlib import contextmanager, closing
from datetime import datetime, timezone
import math
import random
import sqlite3

PADS_A = tuple(range(20, 28))
PADS_B = tuple(range(50, 58))
PADS = PADS_A + PADS_B
PLAY = (29, 59)
DECKS = PADS + (28, 29, 58, 59) + tuple(range(16, 20)) + tuple(range(46, 50)) + (0, 1, 2, 3, 30, 31, 32, 33)
BOARD = tuple(dict.fromkeys(DECKS + tuple(led for led in range(74) if led not in (12, 42))))
MODES = {'pads_a': PADS_A, 'pads_ab': PADS, 'decks_plus': DECKS, 'all_buttons': BOARD, 'endless': BOARD}

# Flash, gap, initial length, growth, seconds per answer, score multiplier.
DIFFICULTIES = {
    'easy': (0.62, 0.26, 2, 1, 6.5, 1),
    'medium': (0.46, 0.20, 3, 1, 4.8, 1.5),
    'hard': (0.33, 0.145, 4, 1, 3.4, 2.2),
    'expert': (0.23, 0.105, 5, 2, 2.5, 3),
    'ultra': (0.155, 0.075, 6, 2, 1.8, 5),
}


def valid_name(value):
    return isinstance(value, str) and 1 <= len(value.strip()) <= 24 and value.strip().isprintable()


class PadGame:
    COUNTDOWN = 3

    def __init__(self):
        self.phase = 'idle'
        self.sequence = []
        self.index = 0
        self.since = 0.0
        self.deadline = 0.0
        self.last_hit = None
        self.last_flash = None
        self.remaining = 0
        self.score = 0
        self.best = 0
        self.level = 1
        self.mode = 'pads_ab'
        self.difficulty = 'medium'
        self.player = 'Player 1'
        self.lit = {}
        self.events = deque(maxlen=16)
        self.event_number = 0
        self.results = []
        self.finalized = True

    @property
    def active(self):
        return self.phase != 'idle'

    def pool(self):
        pool = MODES[self.mode]
        if self.mode == 'endless':
            return pool[:min(len(pool), 4 + 8 * ((self.level - 1) // 2))]
        return pool

    def emit(self, tone, led=None):
        self.event_number += 1
        self.events.append((self.event_number, tone, led))

    def arm(self, mode, difficulty, player):
        self.stop()
        self.mode, self.difficulty, self.player = mode, difficulty, player
        self.phase = 'standby'
        self.score = 0
        self.level = 1

    def start(self, now):
        self.finish()
        self.score = 0
        self.level = 1
        self.finalized = False
        length = DIFFICULTIES[self.difficulty][2]
        self.sequence = random.choices(self.pool(), k=length)
        self.phase = 'countdown'
        self.since = now
        self.remaining = self.COUNTDOWN
        self.last_hit = None
        self.emit('countdown')

    def replay(self, now):
        self.phase = 'sequence'
        self.index = 0
        self.since = now
        self.last_hit = None
        self.last_flash = None

    def finish(self):
        if not self.finalized and self.score:
            self.results.append((self.player, self.mode, self.difficulty, self.score, self.level))
        self.finalized = True

    def stop(self):
        self.finish()
        self.phase = 'idle'
        self.last_hit = None
        self.remaining = 0
        self.lit = {}

    def time_scale(self):
        return max(0.55, 1 - (self.level - 1) * 0.035) if self.mode == 'endless' else 1

    def update(self, now):
        flash, gap, _, _, turn, _ = DIFFICULTIES[self.difficulty]
        if self.phase == 'countdown':
            remaining = max(0, math.ceil(self.COUNTDOWN - (now - self.since)))
            if remaining and remaining != self.remaining:
                self.emit('countdown')
            self.remaining = remaining
            if not self.remaining:
                self.replay(now)
        elif self.phase == 'sequence' and now - self.since >= (flash + gap) * self.time_scale() * len(self.sequence):
            self.phase = 'repeat'
            self.deadline = now + turn * self.time_scale()
            self.remaining = math.ceil(self.deadline - now)
        elif self.phase == 'repeat':
            self.remaining = max(0, math.ceil(self.deadline - now))
            if not self.remaining:
                self.phase = 'timeout'
                self.emit('missed')
                self.finish()
        elif self.phase == 'correct' and now - self.since >= 0.62:
            self.level += 1
            self.sequence.extend(random.choices(self.pool(), k=DIFFICULTIES[self.difficulty][3]))
            self.replay(now)

    def press(self, led, now):
        self.update(now)
        if self.phase in ('standby', 'missed', 'timeout') and led in PLAY:
            self.start(now)
            return
        if self.phase != 'repeat' or led not in self.pool():
            return
        self.last_hit = (led, now)
        if led != self.sequence[self.index]:
            self.phase = 'missed'
            self.remaining = 0
            self.emit('missed', led)
            self.finish()
            return
        self.emit('hit', led)
        self.index += 1
        if self.index == len(self.sequence):
            self.score += round(len(self.sequence) * DIFFICULTIES[self.difficulty][5] * 10)
            self.best = max(self.score, self.best)
            self.phase = 'correct'
            self.remaining = 0
            self.since = now
            self.emit('correct')
        else:
            self.deadline = now + DIFFICULTIES[self.difficulty][4] * self.time_scale()

    def lights(self, now):
        self.update(now)
        frame = {}
        if self.phase == 'standby':
            frame = dict.fromkeys(PLAY, 7)
        elif self.phase == 'sequence':
            flash, gap = DIFFICULTIES[self.difficulty][:2]
            scale = self.time_scale()
            step, fraction = divmod(max(0, now - self.since), (flash + gap) * scale)
            index = min(int(step), len(self.sequence) - 1)
            if fraction < flash * scale:
                led = self.sequence[index]
                frame = {led: (11, 9, 14, 3)[led % 4]}
                if index != self.last_flash:
                    self.last_flash = index
                    self.emit('note', led)
        elif self.phase == 'missed' and self.last_hit is not None:
            frame = {self.last_hit[0]: 1}
        elif self.last_hit is not None and now - self.last_hit[1] < 0.25:
            frame = {self.last_hit[0]: 7}
        self.lit = frame
        return frame

    def snapshot(self):
        return {'phase': self.phase, 'score': self.score, 'best': self.best, 'remaining': self.remaining,
                'level': self.level, 'mode': self.mode, 'difficulty': self.difficulty,
                'pool_size': len(self.pool()), 'lit': dict(self.lit), 'events': list(self.events),
                # Progress for the app: pads in this round, pads shown so far (watching), pads played (your turn).
                'length': len(self.sequence), 'index': self.index,
                'shown': 0 if self.last_flash is None else self.last_flash + 1}


@contextmanager
def scoreboard(folder):
    with closing(sqlite3.connect(folder / 'pad-memory.sqlite3', timeout=0.25)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("""CREATE TABLE IF NOT EXISTS scores (
            id INTEGER PRIMARY KEY, player TEXT NOT NULL, mode TEXT NOT NULL, difficulty TEXT NOT NULL,
            score INTEGER NOT NULL, level INTEGER NOT NULL, played TEXT NOT NULL
        )""")
        yield db


def record_scores(folder, scores):
    date = datetime.now(timezone.utc).isoformat(timespec='seconds')
    with scoreboard(folder) as db:
        db.executemany('INSERT INTO scores(player, mode, difficulty, score, level, played) VALUES (?, ?, ?, ?, ?, ?)',
                       [(*score, date) for score in scores])


def list_scores(folder, mode):
    with scoreboard(folder) as db:
        rows = db.execute('SELECT * FROM scores WHERE mode=? ORDER BY score DESC, level DESC, id DESC LIMIT 100',
                          (mode,))
        return [dict(row) for row in rows]


def change_score(folder, score_id, name):
    with scoreboard(folder) as db:
        if name is None:
            return db.execute('DELETE FROM scores WHERE id=?', (score_id,)).rowcount == 1
        return db.execute('UPDATE scores SET player=? WHERE id=?', (name, score_id)).rowcount == 1


def clear_scores(folder, mode):
    with scoreboard(folder) as db:
        return db.execute('DELETE FROM scores WHERE mode=?', (mode,)).rowcount
