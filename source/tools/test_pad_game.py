"""Pad Memory logic and score storage tests, with no controller or sound output."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mx2_pad_game import BOARD, MODES, PadGame, change_score, clear_scores, list_scores, record_scores


class PadGameTests(unittest.TestCase):
    def test_pools_match_the_controller_and_exclude_shift(self):
        self.assertEqual([len(MODES[key]) for key in ('pads_a', 'pads_ab', 'decks_plus', 'all_buttons')],
                         [8, 16, 36, 72])
        self.assertNotIn(12, BOARD)
        self.assertNotIn(42, BOARD)
        game = PadGame()
        game.arm('endless', 'easy', 'DJ')
        self.assertEqual(len(game.pool()), 4)
        game.level = 3
        self.assertEqual(len(game.pool()), 12)
        game.level = 99
        self.assertEqual(len(game.pool()), 72)

    @patch('mx2_pad_game.random.choices', return_value=[20, 20])
    def test_play_countdown_repeated_notes_and_timeout(self, _):
        game = PadGame()
        game.arm('pads_a', 'easy', 'DJ')
        self.assertEqual(game.lights(0), {29: 7, 59: 7})
        game.press(29, 1)
        self.assertEqual(game.phase, 'countdown')
        self.assertFalse(game.lights(3.9))
        self.assertEqual(game.lights(4), {20: 11})
        self.assertFalse(game.lights(4.7))
        self.assertEqual(game.lights(4.90), {20: 11})
        self.assertEqual([event[2] for event in game.events if event[1] == 'note'], [20, 20])
        self.assertEqual((game.snapshot()['shown'], game.snapshot()['length']), (2, 2))
        game.update(5.9)
        self.assertEqual(game.phase, 'repeat')
        game.press(20, 6)
        self.assertEqual(game.snapshot()['index'], 1)
        game.press(20, 6.1)
        self.assertEqual(game.score, 20)
        game.update(7)
        self.assertEqual(game.level, 2)
        game.update(11)
        game.update(19)
        self.assertEqual(game.phase, 'timeout')
        self.assertEqual(game.results, [('DJ', 'pads_a', 'easy', 20, 2)])
        game.stop()
        self.assertEqual(len(game.results), 1)
        self.assertFalse(game.active)

    def test_scoreboard_reopens_filters_renames_and_removes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            record_scores(root, [('Kai', 'pads_a', 'medium', 250, 4), ('Lee', 'pads_a', 'ultra', 500, 3),
                                 ('Sol', 'endless', 'expert', 800, 5)])
            rows = list_scores(root, 'pads_a')
            self.assertEqual([row['player'] for row in rows], ['Lee', 'Kai'])
            self.assertTrue(change_score(root, rows[1]['id'], 'Max'))
            self.assertTrue(change_score(root, rows[0]['id'], None))
            self.assertEqual([row['player'] for row in list_scores(root, 'pads_a')], ['Max'])
            self.assertEqual(clear_scores(root, 'pads_a'), 1)
            self.assertEqual(list_scores(root, 'pads_a'), [])
            self.assertEqual(len(list_scores(root, 'endless')), 1)
