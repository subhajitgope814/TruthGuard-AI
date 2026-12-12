
document.addEventListener("DOMContentLoaded", function () {

    // ======================================
    // GET HTML ELEMENTS
    // ======================================

    const textAnalyzeBtn = document.getElementById("textAnalyzeBtn");
    const newsText = document.getElementById("newsText");
    const textCounter = document.getElementById("textCounter");

    const urlAnalyzeBtn = document.getElementById("urlAnalyzeBtn");
    const newsUrl = document.getElementById("newsUrl");

    const imageAnalyzeBtn = document.getElementById("imageAnalyzeBtn");
    const imageFile = document.getElementById("imageFile");
    const imageFileName = document.getElementById("imageFileName");

    const videoAnalyzeBtn = document.getElementById("videoAnalyzeBtn");
    const videoFile = document.getElementById("videoFile");
    const videoFileName = document.getElementById("videoFileName");

    const resultContainer = document.getElementById("resultContainer");
    const resultContent = document.getElementById("resultContent");


    // ======================================
    // DASHBOARD STATISTICS
    // ======================================

    async function refreshDashboardStats() {

        try {

            const response = await fetch("/api/stats");
            const data = await response.json();

            if (!response.ok || data.status !== "success") {
                throw new Error("Dashboard statistics unavailable");
            }

            const totalElement = document.getElementById("totalAnalyses");
            const realElement = document.getElementById("realCount");
            const fakeElement = document.getElementById("fakeCount");

            if (totalElement) {
                totalElement.textContent = data.total;
            }

            if (realElement) {
                realElement.textContent = data.real;
            }

            if (fakeElement) {
                fakeElement.textContent = data.fake;
            }

            const modelStatus = document.querySelector(".status-ready");

            if (modelStatus) {

                modelStatus.textContent =
                    data.model_loaded ? "Connected" : "Not Connected";

                if (modelStatus.nextElementSibling) {
                    modelStatus.nextElementSibling.textContent =
                        data.model_loaded
                            ? "Machine learning model connected"
                            : "ML model not connected";
                }
            }

            console.log("Dashboard statistics updated!");

        } catch (error) {

            console.error("Dashboard Error:", error);

        }
    }


    // ======================================
    // SHOW RESULT MESSAGE
    // ======================================

    function showResult(message, type = "error") {

        if (!resultContainer || !resultContent) return;

        resultContainer.hidden = false;
        resultContent.innerHTML = "";

        const messageBox = document.createElement("div");

        messageBox.className = "analysis-message " + type;
        messageBox.textContent = message;

        resultContent.appendChild(messageBox);

        resultContainer.scrollIntoView({
            behavior: "smooth",
            block: "center"
        });
    }


    // ======================================
    // SHOW REAL / FAKE RESULT
    // ======================================

    function showPredictionResult(data) {

        if (!resultContainer || !resultContent) return;

        resultContainer.hidden = false;
        resultContent.innerHTML = "";

        const isFake = data.prediction === "FAKE NEWS";

        const verdict = document.createElement("div");

        verdict.className = isFake
            ? "verdict-card fake"
            : "verdict-card real";

        const heading = document.createElement("h2");

        heading.textContent = isFake
            ? "FAKE NEWS DETECTED"
            : "REAL NEWS PREDICTED";

        const confidence = document.createElement("h3");

        confidence.textContent =
            "Model Confidence: " + data.confidence + "%";

        const description = document.createElement("p");

        description.textContent = isFake
            ? "The machine learning model classified this content as potentially fake."
            : "The machine learning model classified this content as potentially real.";

        verdict.appendChild(heading);
        verdict.appendChild(confidence);
        verdict.appendChild(description);

        resultContent.appendChild(verdict);


        // EXTRACTED TEXT

        if (data.extracted_text) {

            const extractedHeading = document.createElement("h3");

            extractedHeading.textContent = "Extracted Text";

            const extractedBox = document.createElement("pre");

            extractedBox.className = "extracted-text";
            extractedBox.textContent = data.extracted_text;

            resultContent.appendChild(extractedHeading);
            resultContent.appendChild(extractedBox);
        }


        // BACKEND MESSAGE

        if (data.message) {

            const message = document.createElement("p");

            message.className = "result-message";
            message.textContent = data.message;

            resultContent.appendChild(message);
        }


        // DISCLAIMER

        const disclaimer = document.createElement("p");

        disclaimer.className = "result-disclaimer";

        disclaimer.textContent =
            "Note: This is an AI model prediction, not proof of factual accuracy. Always verify news using trusted sources.";

        resultContent.appendChild(disclaimer);


        refreshDashboardStats();

        resultContainer.scrollIntoView({
            behavior: "smooth",
            block: "center"
        });
    }


    // ======================================
    // API REQUEST HANDLER
    // ======================================

    async function sendRequest(url, options) {

        const response = await fetch(url, options);

        const data = await response.json();

        if (!response.ok || data.status !== "success") {

            throw new Error(
                data.message || "Something went wrong."
            );
        }

        return data;
    }


    // ======================================
    // BUTTON LOADING
    // ======================================

    function setLoading(button, loading, loadingText) {

        if (!button) return;

        if (loading) {

            button.dataset.originalText = button.innerHTML;
            button.disabled = true;

            button.innerHTML =
                '<i class="fa-solid fa-spinner fa-spin"></i> ' +
                loadingText;

        } else {

            button.disabled = false;

            button.innerHTML =
                button.dataset.originalText || "Analyze";
        }
    }


    // ======================================
    // TEXT COUNTER
    // ======================================

    if (newsText && textCounter) {

        newsText.addEventListener("input", function () {

            textCounter.textContent = newsText.value.length;

        });
    }


    // ======================================
    // TAB SWITCHING
    // ======================================

    const tabButtons = document.querySelectorAll(".tab-btn");
    const analysisPanels = document.querySelectorAll(".analysis-panel");

    tabButtons.forEach(function (button) {

        button.addEventListener("click", function () {

            const target = button.dataset.tab;

            tabButtons.forEach(function (tab) {
                tab.classList.remove("active");
            });

            analysisPanels.forEach(function (panel) {
                panel.classList.remove("active");
            });

            button.classList.add("active");

            const targetPanel = document.getElementById(target);

            if (targetPanel) {
                targetPanel.classList.add("active");
            }

        });

    });


    // ======================================
    // TEXT ANALYSIS
    // ANY NON-EMPTY TEXT IS ALLOWED
    // ======================================

    if (textAnalyzeBtn && newsText) {

        textAnalyzeBtn.addEventListener("click", async function () {

            const text = newsText.value.trim();

            // Only empty text is rejected
            if (!text) {

                showResult("Please enter some news text.");

                return;
            }

            setLoading(textAnalyzeBtn, true, "Analyzing News...");

            try {

                const data = await sendRequest(
                    "/api/predict",
                    {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json"
                        },
                        body: JSON.stringify({
                            text: text
                        })
                    }
                );

                showPredictionResult(data);

            } catch (error) {

                showResult(error.message);

            } finally {

                setLoading(textAnalyzeBtn, false);

            }

        });

    }


    // ======================================
    // URL ANALYSIS
    // ======================================

    if (urlAnalyzeBtn && newsUrl) {

        urlAnalyzeBtn.addEventListener("click", async function () {

            const url = newsUrl.value.trim();

            if (!url) {

                showResult("Please enter a news article URL.");

                return;
            }

            setLoading(urlAnalyzeBtn, true, "Analyzing URL...");

            try {

                const data = await sendRequest(
                    "/api/predict-url",
                    {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json"
                        },
                        body: JSON.stringify({
                            url: url
                        })
                    }
                );

                showPredictionResult(data);

            } catch (error) {

                showResult(error.message);

            } finally {

                setLoading(urlAnalyzeBtn, false);

            }

        });

    }


    // ======================================
    // IMAGE FILE NAME
    // ======================================

    if (imageFile && imageFileName) {

        imageFile.addEventListener("change", function () {

            imageFileName.textContent =
                imageFile.files.length
                    ? imageFile.files[0].name
                    : "No file selected";

        });
    }


    // ======================================
    // IMAGE ANALYSIS
    // ======================================

    if (imageAnalyzeBtn && imageFile) {

        imageAnalyzeBtn.addEventListener("click", async function () {

            const file = imageFile.files[0];

            if (!file) {

                showResult("Please select an image first.");

                return;
            }

            const allowedTypes = [
                "png", "jpg", "jpeg", "webp",
                "bmp", "tif", "tiff"
            ];

            const extension = file.name
                .split(".")
                .pop()
                .toLowerCase();

            if (!allowedTypes.includes(extension)) {

                showResult("Unsupported image format.");

                return;
            }

            if (file.size > 50 * 1024 * 1024) {

                showResult("Image size must be below 50 MB.");

                return;
            }

            const formData = new FormData();

            formData.append("file", file);

            setLoading(imageAnalyzeBtn, true, "Analyzing Image...");

            try {

                const data = await sendRequest(
                    "/api/predict-image",
                    {
                        method: "POST",
                        body: formData
                    }
                );

                showPredictionResult(data);

            } catch (error) {

                showResult(error.message);

            } finally {

                setLoading(imageAnalyzeBtn, false);

            }

        });

    }


    // ======================================
    // VIDEO FILE NAME
    // ======================================

    if (videoFile && videoFileName) {

        videoFile.addEventListener("change", function () {

            videoFileName.textContent =
                videoFile.files.length
                    ? videoFile.files[0].name
                    : "No file selected";

        });
    }


    // ======================================
    // VIDEO / REEL ANALYSIS
    // ======================================

    if (videoAnalyzeBtn && videoFile) {

        videoAnalyzeBtn.addEventListener("click", async function () {

            const file = videoFile.files[0];

            if (!file) {

                showResult("Please select a video or transcript file.");

                return;
            }

            const allowedTypes = [
                "mp4", "avi", "mov", "mkv", "webm",
                "txt", "srt", "vtt"
            ];

            const extension = file.name
                .split(".")
                .pop()
                .toLowerCase();

            if (!allowedTypes.includes(extension)) {

                showResult(
                    "Unsupported file. Upload MP4, AVI, MOV, MKV, WEBM, TXT, SRT or VTT."
                );

                return;
            }

            if (file.size > 50 * 1024 * 1024) {

                showResult("File size must be below 50 MB.");

                return;
            }

            const formData = new FormData();

            formData.append("file", file);

            setLoading(videoAnalyzeBtn, true, "Analyzing Video...");

            try {

                const data = await sendRequest(
                    "/api/predict-video",
                    {
                        method: "POST",
                        body: formData
                    }
                );

                showPredictionResult(data);

            } catch (error) {

                showResult(error.message);

            } finally {

                setLoading(videoAnalyzeBtn, false);

            }

        });

    }


    // ======================================
    // INITIALIZATION
    // ======================================

    if (resultContainer) {
        resultContainer.hidden = true;
    }

    refreshDashboardStats();

    console.log(
        "TruthGuard AI: Text, URL, Image, Video and Dashboard Connected!"
    );

});
