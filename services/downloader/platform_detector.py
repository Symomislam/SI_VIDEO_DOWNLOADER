from urllib.parse import urlparse

PLATFORMS = {
    "youtube": ("youtube.com", "youtu.be", "youtube-nocookie.com"),
    "facebook": ("facebook.com", "fb.watch"),
    "instagram": ("instagram.com",),
    "tiktok": ("tiktok.com",),
    "telegram": ("t.me", "telegram.me"),
    "x": ("x.com", "twitter.com"),
    "snapchat": ("snapchat.com",),
    "pinterest": ("pinterest.com", "pin.it"),
    "vimeo": ("vimeo.com",),
    "dailymotion": ("dailymotion.com", "dai.ly"),
    "twitch": ("twitch.tv",),
    "reddit": ("reddit.com", "redd.it"),
    "threads": ("threads.net",),
    "likee": ("likee.video", "like.video"),
}

DISPLAY_NAMES = {
    "youtube": "YouTube",
    "facebook": "Facebook",
    "instagram": "Instagram",
    "tiktok": "TikTok",
    "telegram": "Telegram",
    "x": "X / Twitter",
    "snapchat": "Snapchat",
    "pinterest": "Pinterest",
    "vimeo": "Vimeo",
    "dailymotion": "Dailymotion",
    "twitch": "Twitch",
    "reddit": "Reddit",
    "threads": "Threads",
    "likee": "Likee",
    "other": "Other Supported Sites",
}

def detect_platform(url: str) -> dict:
    """Identify a platform from a URL hostname."""
    parsed = urlparse((url or "").strip())
    host = (parsed.hostname or "").lower().rstrip(".")
    host = host.removeprefix("www.")

    for platform, domains in PLATFORMS.items():
        if any(host == domain or host.endswith("." + domain)
               for domain in domains):
            return {
                "key": platform,
                "name": DISPLAY_NAMES[platform],
                "host": host,
                "supported": True,
            }

    return {
        "key": "other",
        "name": DISPLAY_NAMES["other"],
        "host": host,
        "supported": bool(host),
    }
