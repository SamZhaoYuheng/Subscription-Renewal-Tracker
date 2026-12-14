def get_cancel_guide(platform):
    guide_dict = {
        "Netflix": "Open your Netflix account and follow the cancellation steps under membership settings.",
        "Spotify": "Open your Spotify account in a browser and manage your Premium plan.",
        "YouTube": "Go to Purchases and memberships on YouTube and select the membership to cancel.",
        "ChatGPT Plus": "Open ChatGPT settings and manage your subscription.",
    }
    return guide_dict.get(platform, "Check your billing provider’s subscription settings for cancellation options.")
