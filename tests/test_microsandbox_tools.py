from microsandbox_client import MicrosandboxClient


def test_builds_bash_exec_command(tmp_path):
    client = MicrosandboxClient(binary='msb')
    cmd = client.build_exec_command(
        image='microsandbox/python',
        session_dir=str(tmp_path),
        language='bash',
        code='echo 1',
        timeout=30
    )
    assert cmd[:3] == ['msb', 'exe', 'microsandbox/python']
    assert '--volume' in cmd
    assert '-lc' in cmd


def test_rejects_unknown_language(tmp_path):
    client = MicrosandboxClient()
    try:
        client.build_exec_command('microsandbox/python', str(tmp_path), 'ruby', 'puts', 10)
    except ValueError as exc:
        assert 'language' in str(exc)
    else:
        raise AssertionError('expected ValueError')
