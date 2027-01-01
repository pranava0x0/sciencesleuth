import unittest
from check_contribution import safe


class ContributionPrivacy(unittest.TestCase):
    def test_rejects_hidden_encoded_or_plain_markers(self):
        for text in ('<!-- github_login -->', 'session' + '_' + 'x' * 20,
                     'invite_token=sample', 'Models and ' + 'agents',
                     'claude' + '.ai%2Fcode%2Fproject%2Fexample',
                     'file' + ':///example', 'account' + '@example.invalid'):
            self.assertFalse(safe(text))

    def test_allows_normal_research_text(self):
        self.assertTrue(safe('Check 24 pictures against the comparison group. See #12.'))


if __name__ == '__main__':
    unittest.main()
