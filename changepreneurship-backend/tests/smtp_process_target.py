import time


def stall_smtp_process(stage, _timeout, data_started, _result_sender):
    if stage == "data_write":
        data_started.set()
    while True:
        time.sleep(1)


def stall_smtp_resolver_process(delivery, timeout, data_started, result_sender):
    """Run the real child entry with a resolver that never returns."""
    from src.services import email_smtp_executor

    def never_returning_resolver(*_args, **_kwargs):
        while True:
            time.sleep(1)

    email_smtp_executor.socket.getaddrinfo = never_returning_resolver
    email_smtp_executor._smtp_delivery_process_entry(
        delivery,
        timeout,
        data_started,
        result_sender,
    )


def stall_smtp_setup_resolver_process(
    destination,
    timeout,
    data_started,
    result_sender,
):
    """Run setup validation with a resolver that never returns."""
    from src.services import email_smtp_executor

    def never_returning_resolver(*_args, **_kwargs):
        while True:
            time.sleep(1)

    email_smtp_executor.socket.getaddrinfo = never_returning_resolver
    email_smtp_executor._smtp_destination_validation_process_entry(
        destination,
        timeout,
        data_started,
        result_sender,
    )


def report_smtp_process(instruction, _timeout, data_started, result_sender):
    if instruction["data_started"]:
        data_started.set()
    result_sender.send(instruction["result"])


def exit_smtp_process(stage, _timeout, data_started, _result_sender):
    if stage == "data_write":
        data_started.set()
