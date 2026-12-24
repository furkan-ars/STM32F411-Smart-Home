import pytest

from communication.serial_worker import SerialWorker


@pytest.mark.parametrize("reply", ["normal", "stopped", "timeout"])
def test_single_inflight_and_latest_target(reply):
    worker = SerialWorker(protocol_mode="ascii", poll_interval_ms=5000)
    writes = []

    class Port:
        reads = 0

        def write(self, frame):
            writes.append(frame.split())
            return len(frame)

        def read(self, size):
            self.reads += 1
            if self.reads == 1:
                worker.send_ascii_command("SET", 12)
                worker.send_ascii_command("AUTO")
                worker.send_ascii_command("SET", 90)
                return b"999 OK 2640 3200 120 1 0\n"
            if self.reads == 2:
                if reply == "timeout":
                    seq = int(writes[0][0])
                    worker._ascii_inflight[seq] = ("GET", -10.0)
                    return b""
                stopped = int(reply == "stopped")
                return writes[0][0] + f" OK 2640 3200 120 1 {stopped}\n".encode()
            worker._stop_event.set()
            return b""

    worker._serial = Port()
    worker._run_ascii("mock")
    expected = [[b"GET"]]
    if reply == "normal":
        expected.append([b"SET", b"90"])
    elif reply == "timeout":
        expected.append([b"GET"])
    assert [w[1:] for w in writes] == expected
    assert not worker._ascii_queue
