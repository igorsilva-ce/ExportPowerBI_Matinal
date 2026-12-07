import logger


def test_get_logger_reuses_singleton_handlers_without_duplicates():
    log_a = logger.get_logger("UnitTestLoggerA")
    handlers_before = list(log_a.handlers)

    log_a_again = logger.get_logger("UnitTestLoggerA")
    log_b = logger.get_logger("UnitTestLoggerB")

    assert log_a is log_a_again
    assert len(log_a_again.handlers) == len(handlers_before) == 2
    assert log_a.propagate is False
    assert set(log_a.handlers) == set(log_b.handlers)
