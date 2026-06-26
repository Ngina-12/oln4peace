from django.test import TestCase

class PipelineSanityTest(TestCase):
    def test_environment_works(self):
        """A simple test to verify the testing framework executes successfully."""
        self.assertEqual(1 + 1, 2)
