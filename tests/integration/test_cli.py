from voiceflow.main import main


def test_cli_reports_version(capsys) -> None:
    try:
        main(["--version"])
    except SystemExit as error:
        assert error.code == 0

    assert "VoiceFlow 0.1.0" in capsys.readouterr().out


def test_cli_reports_scaffold_status(capsys) -> None:
    assert main([]) == 0
    assert "desktop features are not implemented yet" in capsys.readouterr().out
