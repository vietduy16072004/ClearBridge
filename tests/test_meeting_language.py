import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

from core import AudioBuffer, LocalModels, Pipeline
from meeting_language import (clean_recognized_segment, normalize_recognized_names, prefer_neutral_address,
                              prepare_meeting_english, protected_names, recognized_name_matches,
                              refine_meeting_vietnamese, reply_options)


class MeetingAddressTests(unittest.TestCase):
    def test_listener_pronouns(self):
        examples = (
            ('You can answer it.', 'Anh có thể trả lời.', 'Bạn có thể trả lời.'),
            ('I am just asking you a question.', 'Tôi chỉ hỏi anh một câu.', 'Tôi chỉ hỏi bạn một câu.'),
            ('Is that yours?', 'Của cô à?', 'Của bạn à?'),
            ('Please check your notes.', 'Xin cô kiểm tra ghi chú của cô.', 'Xin bạn kiểm tra ghi chú của bạn.'),
            ('Can you check it?', 'Cậu có thể kiểm tra không?', 'Bạn có thể kiểm tra không?'),
            ('Ask your sister.', 'Chị hãy hỏi chị gái mình.', 'Bạn hãy hỏi chị gái mình.'),
        )
        for english, original, expected in examples:
            with self.subTest(english=english):
                self.assertEqual(prefer_neutral_address(english, original), expected)

    def test_same_sentence_has_listener_and_third_person(self):
        examples = (
            ('He told you.', 'Anh ta đã nói với anh.', 'Anh ta đã nói với bạn.'),
            ('You told him.', 'Anh đã nói với anh ta.', 'Bạn đã nói với anh ta.'),
            ('Tell her you have her file.', 'Nói với cô ấy là anh có hồ sơ của cô ấy.',
             'Nói với cô ấy là bạn có hồ sơ của cô ấy.'),
            ('She said you can answer.', 'Cô nói cô có thể trả lời.', 'Cô nói bạn có thể trả lời.'),
        )
        for english, original, expected in examples:
            with self.subTest(english=english):
                self.assertEqual(prefer_neutral_address(english, original), expected)

    def test_keeps_nouns_and_third_person_without_listener(self):
        examples = (
            ('You are speaking English.', 'Anh đang nói tiếng Anh.', 'Bạn đang nói tiếng Anh.'),
            ('Can you ask your older brother to call?', 'Anh có thể nhờ anh trai gọi không?',
             'Bạn có thể nhờ anh trai gọi không?'),
            ('You can ask the teacher.', 'Cô có thể hỏi cô giáo.', 'Bạn có thể hỏi cô giáo.'),
            ('She has his file.', 'Cô ấy có hồ sơ của anh ấy.', 'Cô ấy có hồ sơ của anh ấy.'),
        )
        for english, original, expected in examples:
            with self.subTest(english=english):
                self.assertEqual(prefer_neutral_address(english, original), expected)


class MeetingTerminologyTests(unittest.TestCase):
    def test_discussion_idioms_keep_the_work_meaning(self):
        self.assertEqual(prepare_meeting_english('Once we have that in place.'), 'Once we have that set up.')
        self.assertEqual(prepare_meeting_english('You get it, right?'), 'you understand, right?')
        self.assertEqual(prepare_meeting_english('Put it in place on your desk.'), 'Put it in place on your desk.')

    def test_ticket_words_depend_on_work_context(self):
        recent = ('Please review the backlog before we can close the work item.',)
        cases = (
            ('Open the ticket.', 'Mở vé.', 'Mở ticket.'),
            ('Owner.', 'Chủ nhân.', 'Người phụ trách.'),
            ('Complete.', 'Hoàn toàn.', 'Hoàn tất.'),
            ('I booked a train ticket.', 'Tôi đã đặt vé tàu.', 'Tôi đã đặt vé tàu.'),
        )
        for source, original, expected in cases:
            with self.subTest(source=source):
                self.assertEqual(refine_meeting_vietnamese(source, original, recent), expected)
        self.assertEqual(refine_meeting_vietnamese('Owner.', 'sở hữu'), 'Người phụ trách.')
        self.assertEqual(refine_meeting_vietnamese('the owner of the boat', 'chủ sở hữu con thuyền'),
                         'chủ sở hữu con thuyền')

    def test_workflow_stays_a_process(self):
        self.assertEqual(refine_meeting_vietnamese('We need a workflow.', 'Chúng ta cần một dòng chảy công việc.'),
                         'Chúng ta cần một quy trình làm việc.')
        self.assertEqual(refine_meeting_vietnamese('Set up a workflow.', 'Thiết lập một nguồn công việc.'),
                         'Thiết lập một quy trình làm việc.')


class MeetingReplyTests(unittest.TestCase):
    def test_description_status_offers_both_answers(self):
        for question in ('Have you described the difference?', 'Have you already described it', 'Did you describe it?'):
            with self.subTest(question=question):
                replies = reply_options(question)
                self.assertEqual([label for label, _ in replies], ['Nếu đã làm', 'Nếu chưa làm'])
                self.assertTrue(replies[0][1].startswith("Yes, I've described"))
                self.assertTrue(replies[1][1].startswith("Not yet. I'll describe"))

    def test_other_status_questions_use_the_correct_action(self):
        for question, expected in (('Did you test the update?', "I've tested it."),
                                   ('Have you checked the logs?', "I've checked it."),
                                   ('Is it ready?', 'it’s ready.'),
                                   ('Are you ready to start?', "I'm ready.")):
            with self.subTest(question=question):
                replies = reply_options(question)
                self.assertIn(expected, replies[0][1])
                self.assertIn('Not yet.', replies[1][1])

    def test_clear_questions_have_actionable_replies_and_unclear_audio_can_ask_to_repeat(self):
        for question in ('What does a high rejection rate mean?', 'Could you check the API?',
                         'How should we fix it?', 'When is the deadline?', 'Who owns this?'):
            with self.subTest(question=question):
                self.assertTrue(reply_options(question))
                self.assertTrue(all('?' not in reply for _, reply in reply_options(question)))
        self.assertIn('group the rejections by reason', reply_options('What does a high rejection rate mean?')[0][1])
        self.assertEqual(reply_options('Have you described the difference?', uncertain=True)[0][0], 'Hỏi lại')


class SpeechRecognitionTests(unittest.TestCase):
    def test_no_names_are_configured_by_default(self):
        names = protected_names()
        text = 'Dewey, can you check it?'
        self.assertEqual(names, ())
        self.assertEqual(normalize_recognized_names(text, names), text)
        self.assertEqual(list(recognized_name_matches(text, names)), [])

    def test_noises_and_long_loops_are_removed(self):
        for sample in ('Um, uh, hmm.', 'Ờ, ừm.', ', '.join(['Duy'] * 32) + ', D',
                       'Thank you. ' * 6):
            with self.subTest(sample=sample):
                self.assertEqual(clean_recognized_segment(sample), '')
        self.assertEqual(clean_recognized_segment('Duy, Duy, Duy, Duy, send the report.'),
                         'send the report.')
        self.assertEqual(clean_recognized_segment('Duy, could you take a look?'),
                         'Duy, could you take a look?')
        self.assertEqual(clean_recognized_segment('Yes, yes.'), 'Yes, yes.')

    def test_mixed_loop_with_short_acronym_variants(self):
        burst = ', '.join(['BW'] * 17 + ['B', 'BWWWW', 'B', 'BWWW', 'B', 'BWWWWW']
                          + ['B'] * 22 + ['Bob'] * 25 + ['BW'] * 9)
        alternating = 'BW, B, BWWWW, B, BWWW, Bob, Bob, B, BW, BW, Bob, B'
        for loop in (burst, alternating):
            with self.subTest(loop=loop):
                self.assertEqual(clean_recognized_segment(loop), '')
                self.assertEqual(clean_recognized_segment(f'The fix is ready. {loop}. Please run QA.'),
                                 'The fix is ready. Please run QA.')

    def test_normal_lists_and_short_repetition_stay(self):
        examples = ('Send the result to Bob, BW, QA, and Duy.',
                    'API, UI, UX, QA, SQL, AWS, staging, production.',
                    'No, no, we need Bob to check it.',
                    'The BW request failed, and Bob is checking it.')
        for sample in examples:
            with self.subTest(sample=sample):
                self.assertEqual(clean_recognized_segment(sample), sample)

    def test_name_spelling_does_not_invent_a_name(self):
        self.assertEqual(normalize_recognized_names('Do, can you check it?', ('Duy',)),
                         'Do, can you check it?')
        self.assertEqual(normalize_recognized_names('duy can check it.', ('Duy',)), 'Duy can check it.')

    def test_name_alias_requires_direct_address(self):
        names = ('Duy', 'An')
        self.assertEqual(normalize_recognized_names('Dewey, could you check the logs?', names),
                         'Duy, could you check the logs?')
        self.assertEqual(normalize_recognized_names('Do you see what I mean?', names), 'Do you see what I mean?')
        self.assertEqual(normalize_recognized_names('Dewey wrote the guide.', names), 'Dewey wrote the guide.')
        self.assertEqual(normalize_recognized_names('Tell Dewey, who wrote the guide.', names),
                         'Tell Dewey, who wrote the guide.')
        self.assertEqual(normalize_recognized_names('Send an email to me.', names), 'Send an email to me.')
        self.assertEqual(normalize_recognized_names('An, please send an email.', names), 'An, please send an email.')
        self.assertEqual(normalize_recognized_names('Dewey, please check the logs.', ('Duy', 'Dewey')),
                         'Dewey, please check the logs.')

    def test_decoder_uses_technical_hints_but_does_not_prompt_names(self):
        model = object.__new__(LocalModels)
        model.asr = Mock()
        model.asr.transcribe.return_value = ([
            SimpleNamespace(text='Um, uh.', avg_logprob=-0.2, no_speech_prob=0.1),
            SimpleNamespace(text='Duy.', avg_logprob=-0.9, no_speech_prob=0.46),
            SimpleNamespace(text='Duy, can you check it?', avg_logprob=-0.2, no_speech_prob=0.2),
        ], None)
        self.assertEqual(model.recognize(None, 'Duy, API, Pete; deployment', ('Duy', 'Pete')),
                         ('Duy, can you check it?', False))
        self.assertIsNone(model.asr.transcribe.call_args.kwargs.get('initial_prompt'))
        self.assertEqual(model.asr.transcribe.call_args.kwargs['hotwords'], 'API, deployment')

    def test_repeated_name_across_decoder_segments_is_removed(self):
        model = object.__new__(LocalModels)
        model.asr = Mock()
        model.asr.transcribe.return_value = ([
            SimpleNamespace(text='Duy.', avg_logprob=-0.15, no_speech_prob=0.1)
        ] * 6, None)
        self.assertEqual(model.recognize(None), ('', False))

    def test_quiet_name_with_audible_speech_is_retained_as_uncertain(self):
        model = object.__new__(LocalModels)
        model.asr = Mock()
        model.asr.transcribe.return_value = ([
            SimpleNamespace(text='Duy.', avg_logprob=-0.78, no_speech_prob=0.12)
        ], None)
        self.assertEqual(model.recognize(None), ('Duy.', True))

    def test_quiet_mode_can_finalize_a_short_name(self):
        models = Mock()
        models.recognize.return_value = ('Duy.', True)
        models.translate.return_value = 'Duy.'
        captions = []
        with patch('core.VoiceDetector'):
            pipeline = Pipeline(models, AudioBuffer(), captions.append, lambda _: None, quiet=True)
        self.assertGreater(pipeline.pre.maxlen, 7)
        pipeline.frames = [np.zeros(512, dtype=np.float32)] * 5
        pipeline.spoken = 3
        pipeline._decode()
        models.recognize.assert_not_called()
        pipeline._decode(final=True)
        self.assertEqual([caption.source for caption in captions], ['Duy.'])
