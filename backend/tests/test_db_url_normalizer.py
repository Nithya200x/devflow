from config.config import normalize_database_url

def test_normalize():
    assert normalize_database_url('postgres://u:p@h/db') == 'postgresql+psycopg2://u:p@h/db'
    assert normalize_database_url('postgresql://u:p@h/db') == 'postgresql+psycopg2://u:p@h/db'
    assert normalize_database_url('postgresql+psycopg2://u:p@h/db') == 'postgresql+psycopg2://u:p@h/db'
    assert normalize_database_url('sqlite:///x.db') == 'sqlite:///x.db'

