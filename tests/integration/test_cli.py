from voiceflow.main import main


def test_cli_reports_version(capsys) -> None:
    try:
        main(["--version"])
    except SystemExit as error:
        assert error.code == 0

    assert "VoiceFlow 0.1.0" in capsys.readouterr().out


def test_cli_reports_bad_configuration(monkeypatch, capsys) -> None:
    monkeypatch.setenv("VOICEFLOW_LOCAL_ONLY", "sometimes")

    # --download-models loads the configuration before anything else heavy.
    assert main(["--download-models"]) == 2
    assert "VOICEFLOW_LOCAL_ONLY" in capsys.readouterr().err
