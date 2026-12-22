import json
import unittest
from unittest.mock import patch

import lab_assistant as assistant


def assistant_page():
    import views
    views._assistant_record('review-user', 'DES')


def voice_page():
    import voice_assistant
    voice_assistant.render('test-voice', 'What was the temperature?', 0, 'en')


class AssistantTests(unittest.TestCase):
    def setUp(self):
        self.items = [
            {'name': 'temperature_c', 'unit': '°C', 'role': 'independent', 'dtype': 'number'},
            {'name': 'time_min', 'unit': 'min', 'role': 'independent', 'dtype': 'number'},
            {'name': 'mixing_method', 'unit': '', 'role': 'controlled', 'data_type': 'text'},
            {'name': 'yield_pct', 'unit': '%', 'role': 'derived', 'data_type': 'number'},
        ]

    def test_partial_record_keeps_missing_fields_and_zero(self):
        response = {'updates': {'temperature_c': {'value': 0, 'unit': '°C'}},
                    'notes': '', 'question': 'How long did it run?'}
        with patch.object(assistant.ai, 'ask', return_value=json.dumps(response)) as call:
            values, _, question = assistant.interpret('0°C', self.items, {}, 'DES', {}, [], 'en')
        self.assertEqual(values, {'temperature_c': 0})
        self.assertEqual(assistant.missing(self.items, values), ['time_min', 'mixing_method'])
        self.assertEqual(question, 'How long did it run?')
        self.assertEqual(call.call_args.args[1]['project'], 'DES')

    def test_rejects_wrong_units_unknown_keys_derived_values_and_nan(self):
        response = {'updates': {'temperature_c': {'value': 120, 'unit': 'K'},
                                'time_min': {'value': float('nan'), 'unit': 'min'},
                                'yield_pct': {'value': 12, 'unit': '%'},
                                'project': {'value': 'Other', 'unit': ''}}}
        with patch.object(assistant.ai, 'ask', return_value=json.dumps(response)):
            values, _, _ = assistant.interpret('unclear', self.items, {}, 'DES', {}, [], 'en')
        self.assertEqual(values, {})

    def test_failed_ai_response_does_not_change_draft(self):
        draft = {'temperature_c': 120}
        with patch.object(assistant.ai, 'ask', return_value='not JSON'):
            self.assertIsNone(assistant.interpret('three hours', self.items, draft, 'DES', {}, [], 'en'))
        self.assertEqual(draft, {'temperature_c': 120})

    def test_next_question_uses_current_project_fields(self):
        self.assertIn('time_min (min)', assistant.question(self.items, {'temperature_c': 120}, 'zh'))

    def test_voice_component_registers_without_asset_manifest(self):
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_function(voice_page, default_timeout=30).run()
        self.assertFalse(at.exception)

    def test_conversation_requires_confirmation_and_saves_only_on_click(self):
        from streamlit.testing.v1 import AppTest
        import views
        import pandas as pd
        with patch.object(views.auth, 'project_variable_items', return_value=self.items), \
             patch.object(views.auth, 'project_formulation', return_value={}), \
             patch.object(views.auth, 'load_results', return_value=pd.DataFrame()), \
             patch.object(views.auth, 'save_results') as save, \
             patch.object(assistant.ai, 'available', return_value=True), \
             patch.object(assistant, 'interpret', return_value=({'temperature_c': 120}, '', 'How long?')):
            at = AppTest.from_function(assistant_page, default_timeout=30).run()
            self.assertFalse(at.exception)
            at.text_area[1].input('120°C').run()
            next(b for b in at.button if b.label == 'Send').click().run()
            self.assertFalse(at.exception)
            self.assertTrue(next(b for b in at.button if b.label == 'Confirm and save new run').disabled)
            save.assert_not_called()
            at.checkbox[0].check().run()
            next(b for b in at.button if b.label == 'Confirm and save new run').click().run()
            self.assertFalse(at.exception)
            save.assert_called_once()
            row = save.call_args.args[1].iloc[0].to_dict()
            self.assertEqual(row['temperature_c'], 120)
            self.assertNotIn('time_min', row)
