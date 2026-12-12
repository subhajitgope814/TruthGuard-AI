# ==========================================
# VIDEO / REEL ANALYSIS
# ==========================================

@app.route("/api/predict-video", methods=["POST"])
def predict_video():

    if model is None:
        return error_response(
            "Machine Learning model is not loaded.",
            500
        )

    uploaded_file = request.files.get("file")

    if not uploaded_file or not uploaded_file.filename:
        return error_response(
            "Please upload a video or transcript."
        )

    filename = os.path.basename(uploaded_file.filename)

    if "." not in filename:
        return error_response("Invalid file filename.")

    extension = filename.rsplit(".", 1)[-1].lower()

    video_extensions = {
        "mp4", "avi", "mov", "mkv", "webm"
    }

    text_extensions = {
        "txt", "srt", "vtt"
    }

    if extension not in video_extensions | text_extensions:
        return error_response(
            "Unsupported video or transcript format."
        )

    original_path = None
    compressed_path = None
    extracted_text = ""

    try:

        # ==================================
        # TRANSCRIPT FILE
        # ==================================

        if extension in text_extensions:

            transcript = uploaded_file.read()

            if len(transcript) > 5 * 1024 * 1024:
                return error_response(
                    "Transcript file is too large."
                )

            extracted_text = transcript.decode(
                "utf-8-sig",
                errors="ignore"
            ).strip()

        # ==================================
        # VIDEO UPLOAD
        # ==================================

        else:

            # Save original uploaded video
            with tempfile.NamedTemporaryFile(
                delete=False,
                suffix="." + extension
            ) as temp_file:

                uploaded_file.save(temp_file)
                original_path = temp_file.name

            # Create compressed MP4 path
            compressed_file = tempfile.NamedTemporaryFile(
                delete=False,
                suffix="_compressed.mp4"
            )

            compressed_path = compressed_file.name
            compressed_file.close()

            # ==================================
            # AUTOMATIC VIDEO COMPRESSION
            # ==================================

            ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()

            command = [
                ffmpeg_path,
                "-y",
                "-i", original_path,

                "-vf",
                "scale=w='min(1280,iw)':h=-2",

                "-c:v", "libx264",
                "-preset", "fast",
                "-crf", "28",
                "-pix_fmt", "yuv420p",

                # Audio is unnecessary for frame OCR
                "-an",

                "-movflags", "+faststart",
                compressed_path
            ]

            process = subprocess.run(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=900
            )

            if process.returncode != 0:
                error_message = process.stderr[-1000:]

                return error_response(
                    "Video compression failed: " + error_message,
                    400
                )

            if not os.path.exists(compressed_path):
                return error_response(
                    "Compressed video was not created."
                )

            if os.path.getsize(compressed_path) == 0:
                return error_response(
                    "Compressed video is empty."
                )

            print(
                "Original video size:",
                round(os.path.getsize(original_path) / (1024 * 1024), 2),
                "MB"
            )

            print(
                "Compressed video size:",
                round(os.path.getsize(compressed_path) / (1024 * 1024), 2),
                "MB"
            )

            # ==================================
            # VIDEO FRAME OCR
            # ==================================

            video = cv2.VideoCapture(compressed_path)

            if not video.isOpened():
                video.release()

                return error_response(
                    "Could not open compressed video."
                )

            try:

                fps = video.get(cv2.CAP_PROP_FPS)

                frame_count = video.get(
                    cv2.CAP_PROP_FRAME_COUNT
                )

                if fps <= 0 or frame_count <= 0:
                    return error_response(
                        "Unable to read video information."
                    )

                duration = frame_count / fps

                sample_count = min(
                    15,
                    max(1, int(duration) + 1)
                )

                for i in range(sample_count):

                    timestamp = (
                        i * duration / sample_count
                        if sample_count > 1
                        else 0
                    )

                    video.set(
                        cv2.CAP_PROP_POS_MSEC,
                        timestamp * 1000
                    )

                    success, frame = video.read()

                    if not success:
                        continue

                    frame_rgb = cv2.cvtColor(
                        frame,
                        cv2.COLOR_BGR2RGB
                    )

                    frame_image = Image.fromarray(frame_rgb)

                    frame_text = pytesseract.image_to_string(
                        frame_image,
                        config="--psm 6"
                    )

                    if frame_text.strip():
                        extracted_text += (
                            "\n" + frame_text.strip()
                        )

            finally:
                video.release()

        # ==================================
        # CHECK EXTRACTED TEXT
        # ==================================

        if not extracted_text.strip():
            return error_response(
                "No readable news text found in the video or transcript."
            )

        # ==================================
        # MACHINE LEARNING PREDICTION
        # ==================================

        result = get_prediction(
            extracted_text,
            "VIDEO",
            filename
        )

        result["message"] = (
            "Video compressed, text extracted, analyzed and saved successfully."
        )

        result["extracted_text"] = extracted_text[:1500]

        return jsonify(result)

    except subprocess.TimeoutExpired:
        return error_response(
            "Video compression took too long. Try a shorter video.",
            400
        )

    except Exception as e:
        return error_response(
            "Video analysis failed: " + str(e),
            400
        )

    finally:

        # Remove original temporary video
        if original_path and os.path.exists(original_path):
            try:
                os.remove(original_path)
            except OSError:
                pass

        # Remove compressed temporary video
        if compressed_path and os.path.exists(compressed_path):
            try:
                os.remove(compressed_path)
            except OSError:
                pass