"""Platform-specific help menu structure and official client download links."""

from __future__ import annotations

from telethon import Button

HELP_GUIDES: dict[str, dict[str, object]] = {
    "android": {
        "label": "📱 اندروید",
        "text_key": "help_android_guide",
        "apps": [
            ("Hiddify · Google Play", "https://play.google.com/store/apps/details?id=app.hiddify.com"),
            ("v2rayNG · دریافت رسمی", "https://github.com/2dust/v2rayNG/releases"),
            ("Happ · APK رسمی", "https://github.com/Happ-proxy/happ-android/releases"),
        ],
    },
    "ios": {
        "label": "🍎 آیفون / iOS",
        "text_key": "help_ios_guide",
        "apps": [
            ("Happ · App Store", "https://apps.apple.com/us/app/happ-proxy-utility/id6504287215"),
            ("V2Box · App Store", "https://apps.apple.com/us/app/v2box-v2ray-client/id6446814690"),
            ("Streisand · App Store", "https://apps.apple.com/us/app/streisand/id6450534064"),
        ],
    },
    "windows": {
        "label": "🪟 ویندوز",
        "text_key": "help_windows_guide",
        "apps": [
            ("Hiddify · دریافت رسمی", "https://github.com/hiddify/hiddify-app/releases"),
            ("v2rayN · دریافت رسمی", "https://github.com/2dust/v2rayN/releases"),
            ("Happ · دریافت رسمی", "https://github.com/Happ-proxy/happ-desktop/releases"),
        ],
    },
    "linux": {
        "label": "🐧 لینوکس",
        "text_key": "help_linux_guide",
        "apps": [
            ("Hiddify · دریافت رسمی", "https://github.com/hiddify/hiddify-app/releases"),
            ("v2rayN · دریافت رسمی", "https://github.com/2dust/v2rayN/releases"),
            ("Happ · دریافت رسمی", "https://github.com/Happ-proxy/happ-desktop/releases"),
        ],
    },
    "mac": {
        "label": "💻 مک",
        "text_key": "help_mac_guide",
        "apps": [
            ("Hiddify · دریافت رسمی", "https://github.com/hiddify/hiddify-app/releases"),
            ("v2rayN · دریافت رسمی", "https://github.com/2dust/v2rayN/releases"),
            ("Happ · دریافت رسمی", "https://github.com/Happ-proxy/happ-desktop/releases"),
        ],
    },
}

TROUBLESHOOTING_TEXT_KEY = "help_troubleshooting_guide"


def help_menu_buttons() -> list[list]:
    """OS picker, troubleshooting, then the ordinary bot home button."""
    rows = [[Button.inline(item["label"], data=f"help_os:{slug}")] for slug, item in HELP_GUIDES.items()]
    rows.append([Button.inline("🛠 راهنمای رفع مشکل اتصال", data="help_troubleshooting")])
    return rows


def help_platform_buttons(platform: str) -> list[list]:
    """Official app links for one platform, followed by a help-menu back button."""
    item = HELP_GUIDES[platform]
    rows = [[Button.url(label, url)] for label, url in item["apps"]]
    rows.append([Button.inline("↩️ بازگشت به انتخاب سیستم", data="backTOhelp")])
    return rows


def help_troubleshooting_buttons() -> list[list]:
    return [
        [Button.url("☎️ پیام به پشتیبانی", "https://t.me/mrphon3vpnbot")],
        [Button.inline("↩️ بازگشت به انتخاب سیستم", data="backTOhelp")],
    ]
