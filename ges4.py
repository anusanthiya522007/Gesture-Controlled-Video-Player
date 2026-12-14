import os
import cv2
import mediapipe as mp
import numpy as np
import time
import vlc
from collections import deque
from PIL import Image, ImageDraw, ImageFont   # pip install pillow  (emoji render panna)

# -----------------------------
# 📌 Video Setup (VLC handles BOTH video display + real audio here)
# -----------------------------
VIDEO_PATHS = ["sample-1.mp4", "sample-8.mp4"]   # 👈 rendu video files inga add pannirukom
current_video_index = 0

vlc_instance = vlc.Instance()
player = vlc_instance.media_player_new()

START_VOLUME = 50
current_volume = START_VOLUME


def load_video(index, start_paused=True):
    """VIDEO_PATHS list-la irundhu 'index' video-va load panni play/pause pannum"""
    global current_video_index, current_volume

    try:
        current_volume = player.audio_get_volume()
        if current_volume < 0:
            current_volume = START_VOLUME
    except Exception:
        pass

    player.stop()

    media = vlc_instance.media_new(VIDEO_PATHS[index])
    player.set_media(media)
    current_video_index = index

    player.play()
    time.sleep(0.3)          # VLC ku window create panna konjam time kudukurom
    player.audio_set_volume(current_volume)

    if start_paused:
        player.set_pause(1)  # 1 = pause, 0 = resume

    print(f"🎬 Loaded video {index + 1}/{len(VIDEO_PATHS)} -> {VIDEO_PATHS[index]}")


def next_video():
    new_index = (current_video_index + 1) % len(VIDEO_PATHS)
    load_video(new_index, start_paused=False)


def previous_video():
    new_index = (current_video_index - 1) % len(VIDEO_PATHS)
    load_video(new_index, start_paused=False)


# Video-va load pannitu PAUSE-la vekurom -> guide screen mudiyura varaikkum
load_video(current_video_index, start_paused=True)

# -----------------------------
# 📌 Webcam Setup
# -----------------------------
cap = cv2.VideoCapture(0)
if not cap.isOpened():
    raise RuntimeError("Webcam open aaganum. Camera connect pannirukka nu check pannunga.")

# -----------------------------
# 📌 Mediapipe Setup
# -----------------------------
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(max_num_hands=1, min_detection_confidence=0.7, min_tracking_confidence=0.7)
mp_draw = mp.solutions.drawing_utils

# -----------------------------
# 📌 Instruction Guide Screen (10 sec, EMOJI icons)
# -----------------------------
GUIDE_SECONDS = 10

# (Name, emoji, description)
# 👉 Emoji venum na inga maathikalam
GUIDE_GESTURES = [
    ("Play",           "✋", "5 fingers open"),
    ("Pause",          "✊", "Fist (close hand)"),
    ("Volume Up",      "🖖", "4 fingers (thumb fold)"),
    ("Volume Down",    "👌", "Middle+Ring+Pinky"),
    ("Next Video",     "👆", "Thumb + Index"),
    ("Previous Video", "🤙", "Thumb + Pinky"),
    ("Forward 5s",     "☝️", "Index only"),
    ("Backward 5s",    "✌️", "Index + Middle"),
]

ICON_SIZE = 100


def load_emoji_font():
    """Unga OS-la irukura color emoji font-a thedi edukum. Kidaikala na None."""
    candidates = [
        ("C:/Windows/Fonts/seguiemj.ttf", 109),                      # Windows
        ("/System/Library/Fonts/Apple Color Emoji.ttc", 160),        # macOS
        ("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109),  # Linux
        ("/usr/share/fonts/noto/NotoColorEmoji.ttf", 109),
    ]
    for path, size in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return None


EMOJI_FONT = load_emoji_font()
if EMOJI_FONT is None:
    print("⚠️ Emoji font kedaikala - text mattum kaatum")


def render_emoji(emoji, out=ICON_SIZE):
    """Oru emoji-ya RGBA image-ah mathi, out x out size-ku resize pannum"""
    if EMOJI_FONT is None:
        return None
    img = Image.new("RGBA", (260, 260), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.text((20, 20), emoji, font=EMOJI_FONT, embedded_color=True)
    bbox = img.getbbox()
    if bbox is None:
        return None
    img = img.crop(bbox)
    scale = out / max(img.size)
    img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))),
                     Image.LANCZOS)
    return img


def build_guide_canvas():
    """Guide screen-a oru thadava mattum build pannum (every frame redraw venam)"""
    canvas = np.zeros((520, 940, 3), dtype=np.uint8)
    canvas[:] = (30, 30, 30)

    cv2.putText(canvas, "Hand Gesture Video Control - How to use", (60, 45),
                cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)

    for idx, (name, emoji, desc) in enumerate(GUIDE_GESTURES):
        col = idx % 4
        row = idx // 4
        x = 40 + col * 225
        y = 90 + row * 190
        cv2.putText(canvas, name, (x, y + 145), cv2.FONT_HERSHEY_SIMPLEX,
                    0.65, (0, 255, 0), 2)
        cv2.putText(canvas, desc, (x, y + 170), cv2.FONT_HERSHEY_SIMPLEX,
                    0.5, (220, 220, 220), 1)

    # Emojis - Pillow vachi paste pannrom
    if EMOJI_FONT is not None:
        pil_canvas = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB))
        for idx, (name, emoji, desc) in enumerate(GUIDE_GESTURES):
            col = idx % 4
            row = idx // 4
            x = 40 + col * 225
            y = 90 + row * 190
            icon = render_emoji(emoji)
            if icon is not None:
                pil_canvas.paste(icon, (x, y + 20), icon)   # icon alpha = mask
        canvas = cv2.cvtColor(np.array(pil_canvas), cv2.COLOR_RGB2BGR)

    return canvas


def show_instructions(seconds=GUIDE_SECONDS):
    """Guide screen kaatum. 'q' press panna False return pannum (exit)."""
    base_canvas = build_guide_canvas()
    start = time.time()
    while True:
        remaining = seconds - (time.time() - start)
        if remaining <= 0:
            return True

        canvas = base_canvas.copy()
        cv2.putText(canvas, f"Video starts in {int(remaining) + 1} sec...  (SPACE = skip, Q = quit)",
                    (60, 500), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 255), 2)

        cv2.imshow("Webcam Feed - Gesture Control", canvas)
        key = cv2.waitKey(30) & 0xFF
        if key == ord(' '):
            return True
        if key == ord('q'):
            return False


# -----------------------------
# 📌 Control Flags
# -----------------------------
current_action = ""
last_action_time = 0        # display text timer
last_gesture_time = 0       # cooldown timer between repeated actions
GESTURE_COOLDOWN = 1.0      # seconds

SEEK_SECONDS = 5            # 1-finger/2-finger seek amount
VOLUME_STEP = 10            # volume up/down step

# -----------------------------
# 📌 Gesture Stability (anti-flicker)
# -----------------------------
STABILITY_FRAMES = 6
gesture_history = deque(maxlen=STABILITY_FRAMES)
last_stable_gesture = None


def seek_video(seconds):
    """VLC player ah 'seconds' amount forward(+)/backward(-) skip pannum"""
    current_ms = player.get_time()
    length_ms = player.get_length()
    new_ms = current_ms + int(seconds * 1000)
    new_ms = max(0, new_ms)
    if length_ms > 0:
        new_ms = min(new_ms, length_ms - 500)
    player.set_time(new_ms)


def change_volume(step):
    """VLC audio volume ah step amount mathi (+/-), 0-100 range clamp pannum"""
    vol = player.audio_get_volume()
    new_vol = max(0, min(100, vol + step))
    player.audio_set_volume(new_vol)
    return new_vol


# -----------------------------
# 📌 Show 10 sec guide, then start video
# -----------------------------
if show_instructions():
    player.set_pause(0)      # guide mudinjadhum video play aagum
    run_main_loop = True
else:
    run_main_loop = False

# -----------------------------
# 📌 Main Loop
# -----------------------------
while run_main_loop:
    success, img = cap.read()
    if not success:
        break

    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    result = hands.process(img_rgb)

    if result.multi_hand_landmarks:
        for handLms in result.multi_hand_landmarks:

            lm_list = []
            h, w, c = img.shape
            for id, lm in enumerate(handLms.landmark):
                cx, cy = int(lm.x * w), int(lm.y * h)
                lm_list.append((cx, cy))

            fingers = []
            if lm_list:
                # Thumb (open/close - x direction based)
                fingers.append(1 if lm_list[4][0] > lm_list[3][0] else 0)
                # Other fingers - up(1)/down(0) based on tip vs pip y position
                fingers.append(1 if lm_list[8][1] < lm_list[6][1] else 0)   # Index
                fingers.append(1 if lm_list[12][1] < lm_list[10][1] else 0) # Middle
                fingers.append(1 if lm_list[16][1] < lm_list[14][1] else 0) # Ring
                fingers.append(1 if lm_list[20][1] < lm_list[18][1] else 0) # Pinky

            total_fingers = fingers.count(1)

            now = time.time()

            # -----------------------------
            # Step 1: raw gesture for THIS frame
            # -----------------------------
            detected = None
            if total_fingers == 5:
                detected = "Play"

            elif total_fingers == 0:
                detected = "Pause"

            # Index + Middle + Ring + Pinky up (thumb folded) -> Volume Up
            elif (fingers[0] == 0 and fingers[1] == 1 and fingers[2] == 1
                    and fingers[3] == 1 and fingers[4] == 1):
                detected = "Volume Up"

            # Middle + Ring + Pinky up (index & thumb folded) -> Volume Down
            elif (fingers[0] == 0 and fingers[1] == 0 and fingers[2] == 1
                    and fingers[3] == 1 and fingers[4] == 1):
                detected = "Volume Down"

            # Thumb + Index up only -> Next Video
            elif (fingers[0] == 1 and fingers[1] == 1 and fingers[2] == 0
                    and fingers[3] == 0 and fingers[4] == 0):
                detected = "Next Video"

            # Thumb + Pinky up only -> Previous Video
            elif (fingers[0] == 1 and fingers[1] == 0 and fingers[2] == 0
                    and fingers[3] == 0 and fingers[4] == 1):
                detected = "Previous Video"

            # 1 finger (Index only, thumb folded) -> Forward 5 sec
            elif (fingers[0] == 0 and fingers[1] == 1 and fingers[2] == 0
                    and fingers[3] == 0 and fingers[4] == 0):
                detected = "Forward 5s"

            # 2 fingers (Index + Middle, thumb folded) -> Backward 5 sec
            elif (fingers[0] == 0 and fingers[1] == 1 and fingers[2] == 1
                    and fingers[3] == 0 and fingers[4] == 0):
                detected = "Backward 5s"

            gesture_history.append(detected)

            # -----------------------------
            # Step 2: gesture "stable" only if SAME gesture appeared in
            # every one of the last STABILITY_FRAMES frames
            # -----------------------------
            if (len(gesture_history) == STABILITY_FRAMES
                    and detected is not None
                    and all(g == detected for g in gesture_history)):
                stable_gesture = detected
            else:
                stable_gesture = None

            cooldown_ok = (now - last_gesture_time) > GESTURE_COOLDOWN

            # -----------------------------
            # Step 3: fire the action
            # -----------------------------
            if stable_gesture == "Play":
                player.set_pause(0)
                current_action = "Play"
                last_action_time = now

            elif stable_gesture == "Pause":
                player.set_pause(1)
                current_action = "Pause"
                last_action_time = now

            elif stable_gesture is not None and cooldown_ok:
                current_action = stable_gesture
                last_action_time = now
                last_gesture_time = now
                last_stable_gesture = stable_gesture

                if stable_gesture == "Volume Up":
                    new_vol = change_volume(VOLUME_STEP)
                    print(f"🔊 Volume Up -> {new_vol}%")

                elif stable_gesture == "Volume Down":
                    new_vol = change_volume(-VOLUME_STEP)
                    print(f"🔉 Volume Down -> {new_vol}%")

                elif stable_gesture == "Forward 5s":
                    seek_video(SEEK_SECONDS)
                    print("⏩ Forward 5s")

                elif stable_gesture == "Backward 5s":
                    seek_video(-SEEK_SECONDS)
                    print("⏪ Backward 5s")

                elif stable_gesture == "Next Video":
                    next_video()
                    print("⏭️ Next Video")
                    gesture_history.clear()

                elif stable_gesture == "Previous Video":
                    previous_video()
                    print("⏮️ Previous Video")
                    gesture_history.clear()

            if stable_gesture is None:
                last_stable_gesture = None

            # Draw hand landmarks
            mp_draw.draw_landmarks(img, handLms, mp_hands.HAND_CONNECTIONS)

    # -----------------------------
    # 📌 Show Action + Volume + Current Video on Webcam Feed
    # -----------------------------
    if time.time() - last_action_time < 2 and current_action != "":
        cv2.putText(img, current_action, (30, 60), cv2.FONT_HERSHEY_SIMPLEX,
                    1.5, (0, 255, 0), 3)

    cv2.putText(img, f"Volume: {player.audio_get_volume()}%", (30, 110),
                cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 0), 2)

    cv2.putText(img, f"Video: {current_video_index + 1}/{len(VIDEO_PATHS)} - {VIDEO_PATHS[current_video_index]}",
                (30, 150), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 200, 255), 2)

    cv2.imshow("Webcam Feed - Gesture Control", img)

    key = cv2.waitKey(30) & 0xFF
    if key == ord('q'):
        break

# -----------------------------
# 📌 Cleanup
# -----------------------------
player.stop()
cap.release()
cv2.destroyAllWindows()
