from sshton.models import AppConfig, TunnelProfile


def test_selected_profile_fallback() -> None:
    config = AppConfig(selected_profile="missing", profiles=[TunnelProfile(name="a")])
    selected = config.get_selected_profile()
    assert selected.name == "a"
    assert config.selected_profile == "a"
