"""Protocol tests — encode/decode/validate and stream parsing."""

from fares_deck import protocol


def test_hello_round_trip():
    msg = protocol.make_hello()
    assert msg["id"] == "FARES-DECK"
    assert msg["buttons"] == 11
    assert protocol.decode_line(protocol.encode(msg)) == msg


def test_btn_press_release():
    assert protocol.decode_line('{"t":"btn","n":1,"s":1}') == {
        "t": "btn", "n": 1, "s": 1}
    assert protocol.decode_line('{"t":"btn","n":5,"s":0}') == {
        "t": "btn", "n": 5, "s": 0}


def test_pot_values():
    assert protocol.decode_line('{"t":"pot","v":0}') == {"t": "pot", "v": 0}
    assert protocol.decode_line('{"t":"pot","v":1023}') == {
        "t": "pot", "v": 1023}
    assert protocol.decode_line('{"t":"pot","v":1024}') is None
    assert protocol.decode_line('{"t":"pot","v":-1}') is None
    assert protocol.decode_line('{"t":"pot","v":"512"}') is None


def test_button_number_range():
    assert protocol.decode_line('{"t":"btn","n":0,"s":1}') is None
    # Default button count is 11 (firmware 1.1.0): 11 is valid, 12 is not.
    assert protocol.decode_line('{"t":"btn","n":11,"s":1}') == {
        "t": "btn", "n": 11, "s": 1}
    assert protocol.decode_line('{"t":"btn","n":12,"s":1}') is None
    assert protocol.decode_line('{"t":"btn","n":6,"s":1}',
                                button_count=8) == {"t": "btn", "n": 6, "s": 1}
    assert protocol.decode_line('{"t":"btn","n":9,"s":1}',
                                button_count=5) is None
    assert protocol.decode_line('{"t":"btn","n":1,"s":2}') is None
    assert protocol.decode_line('{"t":"btn","n":1.5,"s":1}') is None


def test_malformed_lines_return_none():
    assert protocol.decode_line("") is None
    assert protocol.decode_line("   ") is None
    assert protocol.decode_line("not json") is None
    assert protocol.decode_line("{bad json") is None
    assert protocol.decode_line("[1, 2, 3]") is None
    assert protocol.decode_line('{"t":"unknown"}') is None
    assert protocol.decode_line('{"n":1}') is None
    assert protocol.decode_line('{"t":"hello","id":"OTHER"}') is None
    assert protocol.decode_line(b'{"t":"hb"}') == {"t": "hb"}
    assert protocol.decode_line(b"\xff\xfe bad utf8") is None


def test_parse_stream_splits_and_counts():
    data = (b'{"t":"btn","n":1,"s":1}\n'
            b'garbage\n'
            b'{"t":"pot","v":512}\n'
            b'{"t":"btn","n":2,"s":0}')
    messages, malformed, remainder = protocol.parse_stream(data)
    assert messages == [{"t": "btn", "n": 1, "s": 1},
                        {"t": "pot", "v": 512}]
    assert malformed == 1
    assert remainder == b'{"t":"btn","n":2,"s":0}'
    # The remainder completes on the next chunk.
    messages, malformed, remainder = protocol.parse_stream(remainder + b"\n")
    assert messages == [{"t": "btn", "n": 2, "s": 0}]
    assert malformed == 0
    assert remainder == b""


def test_all_message_builders():
    assert protocol.make_ping() == {"t": "ping"}
    assert protocol.make_pong() == {"t": "pong"}
    assert protocol.make_ok() == {"t": "ok"}
    assert protocol.make_hb() == {"t": "hb"}
    assert protocol.make_btn(2, True) == {"t": "btn", "n": 2, "s": 1}
    assert protocol.make_pot(700) == {"t": "pot", "v": 700}
    assert protocol.make_err("E1", "oops")["t"] == "err"
    for msg in (protocol.make_ping(), protocol.make_pong(),
                protocol.make_ok(), protocol.make_hb(),
                protocol.make_btn(1, True), protocol.make_pot(0),
                protocol.make_hello()):
        assert protocol.decode_line(protocol.encode(msg)) == msg
