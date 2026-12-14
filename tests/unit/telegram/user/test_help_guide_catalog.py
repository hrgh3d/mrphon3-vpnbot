from app.telegram.user.help_guide import HELP_GUIDES, TROUBLESHOOTING_TEXT_KEY


def test_help_catalog_has_the_five_requested_platforms():
    assert set(HELP_GUIDES) == {"android", "ios", "windows", "linux", "mac"}
    assert TROUBLESHOOTING_TEXT_KEY == "help_troubleshooting_guide"


def test_each_platform_has_at_most_three_official_https_download_links():
    for platform, guide in HELP_GUIDES.items():
        apps = guide["apps"]
        assert 1 <= len(apps) <= 3, platform
        assert all(label and url.startswith("https://") for label, url in apps), platform


def test_mobile_catalog_matches_platform_availability():
    android_labels = [label for label, _ in HELP_GUIDES["android"]["apps"]]
    ios_labels = [label for label, _ in HELP_GUIDES["ios"]["apps"]]

    assert any("v2rayNG" in label for label in android_labels)
    assert any("APK" in label for label in android_labels)
    assert all("App Store" in label for label in ios_labels)
    assert {"Happ", "V2Box", "Streisand"} <= {label.split(" · ")[0] for label in ios_labels}
