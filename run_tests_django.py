import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'condominium.settings')

import django
django.setup()

import unittest

if __name__ == '__main__':
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromName('finance.tests.test_finance_api')
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    if not result.wasSuccessful():
        raise SystemExit(1)
