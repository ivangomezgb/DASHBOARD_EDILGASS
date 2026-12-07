from rest_framework import serializers


class AccessibilityPrefsSerializer(serializers.Serializer):
    font_scale = serializers.IntegerField(min_value=90, max_value=140, default=100)
    high_contrast = serializers.BooleanField(default=False)
    dyslexia_font = serializers.BooleanField(default=False)
    reduced_motion = serializers.BooleanField(default=False)
    color_blind_mode = serializers.ChoiceField(
        choices=["none", "protanopia", "deuteranopia", "tritanopia", "grayscale"],
        default="none",
    )
    focus_highlight = serializers.BooleanField(default=True)
    line_spacing = serializers.ChoiceField(
        choices=["normal", "comfortable", "wide"],
        default="normal",
    )
    screen_reader_announcements = serializers.BooleanField(default=True)
    voice_reading = serializers.BooleanField(default=False)
