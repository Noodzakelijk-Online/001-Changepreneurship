import time


def stall_smtp_process(stage, _timeout, data_started, _result_sender):
    if stage == "data_write":
        data_started.set()
    while True:
        time.sleep(1)


def report_smtp_process(instruction, _timeout, data_started, result_sender):
    if instruction["data_started"]:
        data_started.set()
    result_sender.send(instruction["result"])


def exit_smtp_process(stage, _timeout, data_started, _result_sender):
    if stage == "data_write":
        data_started.set()
