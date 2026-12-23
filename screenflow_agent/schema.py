"""The order values are stored in. See docs/FORMAT.md.

Each entity stores its lasting attributes alphabetically, its parent's first, then
empty slots for everything Core Data works out itself (`blanks`).
"""
MEDIA_SOURCE = """addedWhen audioChannelCount audioMaximumVolume clutchAudioStreamID
clutchVideoStreamID contentUUID durationAsSeconds durationTimescale durationValue filePath
filePathBookmark hasAudio hasVideo livesInPackage metadata order originalLocationBookmark
prettyName recordedWhen shownInMediaLibrary thumbnailInPointTimescale thumbnailInPointValue
type videoHasAlphaChannel videoHeight videoLongestGOPLength videoWidth""".split()

MEDIA_CLIP = """activeMediaType alpha audioAutoLevel audioDucking audioDuckingPercent
audioEffect audioEffectAmount audioEffectName audioMaximumVolume audioRemoveBackgroundNoise
audioRemoveBackgroundNoiseSuppressionAmount blobStyle blurSize brightness contentsRectData
contrast dropShadow duration enabled forceAudioToStereo freezeFrame inPoint locked muteVolume
positionX positionY positionZ prettyName reflection reflectionOffset reverse rotationX
rotationY rotationZ roundedCornerAmount saturation scaleX scaleY shadowAngle shadowColor
shadowOffset shadowOpacity speed startTime volume zorder""".split()

TEXT_CLIP = MEDIA_CLIP + """contentSizeAsString backgroundColor backgroundImageFileBookmark
backgroundImageFilePath backgroundImageFillType backgroundProperties backgroundType
buildInAnimationDurationSeconds buildInAnimationEnabled buildInAnimationName
buildInAnimationProperties buildOutAnimationDurationSeconds buildOutAnimationEnabled
buildOutAnimationName buildOutAnimationProperties cornerRound innerMarginLeft innerMarginTop
margin textString useBackground wrappingMode""".split()

VIDEO_ACTION = """duration interpolation order startTime templateIdentifier alpha blurSize
brightness contentSizeAsString contentsRectData contrast dropShadow enableVideoMotionEffect
lockDurationToMotionDuration positionX positionY positionZ reflection reflectionOffset rotationX
rotationY rotationZ roundedCornerAmount saturation scaleX scaleY shadowAngle shadowColor
shadowOffset shadowOpacity videoMotionEffect videoMotionEffectProperties""".split()

# entity: (fields, blanks)
ENTITIES = {
    "MediaSource": (MEDIA_SOURCE, 6),
    "MediaClip": (MEDIA_CLIP, 12),
    "TextClip": (TEXT_CLIP, 15),
    "VideoAction": (VIDEO_ACTION, 4),
    "Track": ("audioEnabled videoEnabled zorder".split(), 1),
    "AudioChannelsMix": ([], 3),
    "AudioChannelMix": ("gain hidden pan".split(), 3),
    "DocumentProperties": ("activeRect audioMonitorActive backgroundColor canvasSize filePath "
                           "frameStepDuration maximumVisibleZorder propertyDictionary timeScale "
                           "volume".split(), 0),
}


def pack(entity, values):
    fields, blanks = ENTITIES[entity]
    unknown = set(values) - set(fields)
    if unknown:
        raise KeyError(f"{entity} has no {sorted(unknown)}")
    return [values.get(f) for f in fields] + [None] * blanks


def unpack(entity, values):
    """The named values. Any clip starts with MediaClip's fields, so those always read."""
    if entity in ENTITIES:
        fields, blanks = ENTITIES[entity]
        if len(values) != len(fields) + blanks:
            return None
        return dict(zip(fields, values))
    if entity.endswith("Clip") and len(values) >= len(MEDIA_CLIP):
        return dict(zip(MEDIA_CLIP, values))
    return None
