r"""Visual themes shared by make_video.py and make_thumb.py.

pipeline.py picks one at random per short and writes it to theme.txt;
the renderers read it back so re-runs keep the same look.
Add a theme by adding a dict entry here - nothing else needs to change.

Video fields: bg_top, bg_bot, page_ink, page_dim, title_ink, borders, vignette, fade_color
Thumbnail fields: thumb_bg_top, thumb_bg_bot, thumb_ink, thumb_glow, thumb_shadow, thumb_stars, frame, frame_rgb
"""

DARK = {
    "bg_top": 0x15151F,
    "bg_bot": 0x000000,
    "page_ink": "&H00FFFFFF",
    "page_dim": "&H00505050",
    "title_ink": "&H00FFFFFF",
    "borders": [(44, 44, 992, 1832, 3, 0xFFFFFF, 0.75)],
    "vignette": True,
    "fade_color": "black",
    "thumb_bg_top": (21, 21, 31),
    "thumb_bg_bot": (0, 0, 0),
    "thumb_ink": (255, 214, 140),
    "thumb_glow": (160, 140, 90),
    "thumb_shadow": (0, 0, 0),
    "thumb_stars": True,
    "frame": [(44, 44, 992, 1832, 3)],
    "frame_rgb": (208, 208, 208),
}

PAPER = {
    "bg_top": 0xFEFDF8,
    "bg_bot": 0xF1EFE7,
    "page_ink": "&H00000000",
    "page_dim": "&H00B8BEBE",
    "title_ink": "&H00000000",
    "borders": [
        (30, 30, 1020, 1860, 2, 0x0A0A0A, 1.0),
        (54, 54, 972, 1812, 6, 0x0A0A0A, 1.0),
    ],
    "vignette": False,
    "fade_color": "white",
    "thumb_bg_top": (253, 252, 247),
    "thumb_bg_bot": (241, 239, 231),
    "thumb_ink": (16, 16, 16),
    "thumb_glow": (208, 205, 192),
    "thumb_shadow": (186, 184, 174),
    "thumb_stars": False,
    "frame": [
        (30, 30, 1020, 1860, 2),
        (54, 54, 972, 1812, 6),
    ],
    "frame_rgb": (10, 10, 10),
}

INK = {
    "bg_top": 0x111A2E,
    "bg_bot": 0x060B16,
    "page_ink": "&H0078C8E8",
    "page_dim": "&H00846C60",
    "title_ink": "&H0090D4F0",
    "borders": [(44, 44, 992, 1832, 3, 0xE8C878, 0.70)],
    "vignette": True,
    "fade_color": "black",
    "thumb_bg_top": (17, 26, 46),
    "thumb_bg_bot": (6, 11, 22),
    "thumb_ink": (232, 200, 120),
    "thumb_glow": (110, 90, 45),
    "thumb_shadow": (0, 0, 0),
    "thumb_stars": True,
    "frame": [(44, 44, 992, 1832, 3)],
    "frame_rgb": (205, 175, 105),
}

SEPIA = {
    "bg_top": 0xF5EBD9,
    "bg_bot": 0xE9DCC4,
    "page_ink": "&H001F2E3A",
    "page_dim": "&H0094ACBA",
    "title_ink": "&H0014222E",
    "borders": [
        (30, 30, 1020, 1860, 2, 0x4A3826, 1.0),
        (54, 54, 972, 1812, 6, 0x4A3826, 1.0),
    ],
    "vignette": False,
    "fade_color": "0xF5EBD9",
    "thumb_bg_top": (245, 235, 217),
    "thumb_bg_bot": (233, 220, 196),
    "thumb_ink": (58, 46, 31),
    "thumb_glow": (214, 196, 160),
    "thumb_shadow": (196, 182, 156),
    "thumb_stars": False,
    "frame": [
        (30, 30, 1020, 1860, 2),
        (54, 54, 972, 1812, 6),
    ],
    "frame_rgb": (74, 56, 38),
}

THEMES = {"dark": DARK, "paper": PAPER, "ink": INK, "sepia": SEPIA}


def get(name):
    return THEMES.get((name or "").strip().lower(), THEMES["dark"])
