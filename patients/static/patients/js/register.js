(function () {
    "use strict";

    document.documentElement.classList.add("js");

    var page = document.querySelector(".registration-page");
    var form = document.querySelector("[data-registration-form]");
    var feedbackModal = document.querySelector("[data-feedback-modal]");
    var counters = document.querySelectorAll("[data-counter]");
    var revealItems = document.querySelectorAll(".reveal");
    var stickyCta = document.querySelector("[data-sticky-cta]");
    var progressFields = document.querySelectorAll("[data-progress-field]");
    var progressBar = document.querySelector("[data-form-progress-bar]");
    var progressText = document.querySelector("[data-form-progress-text]");
    var formatter = new Intl.NumberFormat("fa-IR");
    var analyticsUrl = page ? page.dataset.analyticsUrl : "";
    var csrfInput = document.querySelector('input[name="csrfmiddlewaretoken"]');
    var csrfToken = csrfInput ? csrfInput.value : "";
    var sentKeys = {};
    var counterStarted = false;
    var scrollTicking = false;
    var scrollDepths = [25, 50, 75, 100];
    var digitMap = {
        "۰": "0",
        "۱": "1",
        "۲": "2",
        "۳": "3",
        "۴": "4",
        "۵": "5",
        "۶": "6",
        "۷": "7",
        "۸": "8",
        "۹": "9",
        "٠": "0",
        "١": "1",
        "٢": "2",
        "٣": "3",
        "٤": "4",
        "٥": "5",
        "٦": "6",
        "٧": "7",
        "٨": "8",
        "٩": "9"
    };

    function normalizeDigits(value) {
        return String(value || "")
            .replace(/[۰-۹٠-٩]/g, function (digit) {
                return digitMap[digit] || digit;
            })
            .replace(/[\s\-‐‑–—()（）./_,،٬\u200c\u200e\u200f]/g, "");
    }

    function sendEngagement(eventType, metadata) {
        if (!analyticsUrl || !eventType || !window.fetch) {
            return;
        }

        window.fetch(analyticsUrl, {
            method: "POST",
            credentials: "same-origin",
            keepalive: true,
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": csrfToken
            },
            body: JSON.stringify({
                event_type: eventType,
                metadata: metadata || {}
            })
        }).catch(function () {
            return null;
        });
    }

    function sendOnce(key, eventType, metadata) {
        if (sentKeys[key]) {
            return;
        }

        sentKeys[key] = true;
        sendEngagement(eventType, metadata);
    }

    function animateCounter(counter) {
        var target = Number(counter.dataset.target || 0);
        var duration = 1200;
        var startTime = null;

        function tick(timestamp) {
            if (!startTime) {
                startTime = timestamp;
            }

            var progress = Math.min((timestamp - startTime) / duration, 1);
            var eased = 1 - Math.pow(1 - progress, 3);
            counter.textContent = formatter.format(Math.round(target * eased));

            if (progress < 1) {
                window.requestAnimationFrame(tick);
            }
        }

        window.requestAnimationFrame(tick);
    }

    function startCounters() {
        if (counterStarted) {
            return;
        }

        counterStarted = true;
        counters.forEach(animateCounter);
    }

    function updateScrollState() {
        var scrollable = document.documentElement.scrollHeight - window.innerHeight;
        var progress = scrollable > 0 ? window.scrollY / scrollable : 0;
        var safeProgress = Math.max(0, Math.min(progress, 1));

        document.documentElement.style.setProperty("--scroll-progress", safeProgress);

        if (stickyCta) {
            stickyCta.classList.toggle("is-visible", window.scrollY > 520);
        }

        scrollDepths.forEach(function (depth) {
            if (safeProgress * 100 >= depth) {
                sendOnce("scroll-" + depth, "scroll_depth", { depth: String(depth) });
            }
        });

        scrollTicking = false;
    }

    function requestScrollUpdate() {
        if (scrollTicking) {
            return;
        }

        scrollTicking = true;
        window.requestAnimationFrame(updateScrollState);
    }

    function isFieldComplete(input) {
        if (!input) {
            return false;
        }

        var value = input.value.trim();
        if (input.name === "national_code") {
            return normalizeDigits(value).length === 10;
        }

        if (input.name === "mobile") {
            var mobile = normalizeDigits(value);
            return mobile.length === 11 && mobile.indexOf("09") === 0;
        }

        return value.length > 0;
    }

    function updateFormProgress() {
        var completeCount = 0;

        progressFields.forEach(function (field) {
            var input = field.querySelector("input");
            var complete = isFieldComplete(input);
            field.classList.toggle("is-complete", complete);

            if (complete) {
                completeCount += 1;
                sendOnce("field-" + input.name, "field_complete", {
                    field_name: input.name
                });
            }
        });

        if (progressBar) {
            progressBar.style.width = ((completeCount / 4) * 100) + "%";
        }

        if (progressText) {
            progressText.textContent = formatter.format(completeCount) + " از ۴ بخش تکمیل شده";
        }
    }

    document.querySelectorAll("[data-track-click]").forEach(function (element) {
        element.addEventListener("click", function () {
            sendEngagement(element.dataset.trackClick, {
                cta_location: element.dataset.ctaLocation || ""
            });
        });
    });

    if ("IntersectionObserver" in window) {
        var revealObserver = new IntersectionObserver(function (entries) {
            entries.forEach(function (entry) {
                if (entry.isIntersecting) {
                    entry.target.classList.add("is-visible");
                    revealObserver.unobserve(entry.target);
                }
            });
        }, { threshold: 0.08, rootMargin: "0px 0px 10% 0px" });

        revealItems.forEach(function (item) {
            revealObserver.observe(item);
        });

        var counterObserver = new IntersectionObserver(function (entries) {
            entries.forEach(function (entry) {
                if (entry.isIntersecting) {
                    startCounters();
                    counterObserver.disconnect();
                }
            });
        }, { threshold: 0.3 });

        counters.forEach(function (counter) {
            counterObserver.observe(counter);
        });

        var sectionObserver = new IntersectionObserver(function (entries) {
            entries.forEach(function (entry) {
                if (entry.isIntersecting) {
                    sendOnce(
                        "section-" + entry.target.dataset.trackSection,
                        "section_view",
                        { section: entry.target.dataset.trackSection }
                    );
                }
            });
        }, { threshold: 0.28 });

        document.querySelectorAll("[data-track-section]").forEach(function (section) {
            sectionObserver.observe(section);
        });
    } else {
        revealItems.forEach(function (item) {
            item.classList.add("is-visible");
        });
        startCounters();
    }

    updateScrollState();
    window.addEventListener("scroll", requestScrollUpdate, { passive: true });
    window.addEventListener("resize", requestScrollUpdate);

    if (feedbackModal) {
        var feedbackDialog = feedbackModal.querySelector('[role="dialog"]');
        var feedbackDismissButtons = feedbackModal.querySelectorAll("[data-dismiss-feedback]");
        var closeFeedback = function () {
            feedbackModal.hidden = true;
            feedbackModal.style.display = "none";

            if (firstInvalidInput) {
                firstInvalidInput.focus({ preventScroll: true });
                firstInvalidInput.scrollIntoView({ behavior: "smooth", block: "center" });
            }
        };

        if (feedbackDialog) {
            feedbackDialog.focus();
        }

        feedbackDismissButtons.forEach(function (button) {
            button.addEventListener("click", closeFeedback);
        });

        feedbackModal.addEventListener("click", function (event) {
            if (event.target === feedbackModal) {
                closeFeedback();
            }
        });

        document.addEventListener("keydown", function (event) {
            if (event.key === "Escape" && !feedbackModal.hidden) {
                closeFeedback();
            }
        });
    }

    if (!form) {
        return;
    }

    form.querySelectorAll('input[inputmode="numeric"]').forEach(function (input) {
        input.addEventListener("input", function () {
            var normalized = normalizeDigits(input.value);
            if (input.value !== normalized) {
                input.value = normalized;
            }
        });
    });

    form.querySelectorAll("input").forEach(function (input) {
        input.addEventListener("focus", function () {
            sendOnce("form-start", "form_start", { section: "form" });
        });
        input.addEventListener("input", updateFormProgress);
        input.addEventListener("blur", updateFormProgress);
    });

    form.querySelectorAll(".form-field.has-error").forEach(function (field) {
        var input = field.querySelector("input");
        var errors = field.querySelector(".field-errors");

        if (input) {
            input.setAttribute("aria-invalid", "true");
            if (errors && errors.id) {
                var describedBy = input.getAttribute("aria-describedby") || "";
                input.setAttribute("aria-describedby", (describedBy + " " + errors.id).trim());
            }
        }
    });

    var firstInvalidInput = form.querySelector('[aria-invalid="true"]');
    if (firstInvalidInput && !feedbackModal) {
        window.requestAnimationFrame(function () {
            firstInvalidInput.focus({ preventScroll: true });
            firstInvalidInput.scrollIntoView({ behavior: "smooth", block: "center" });
        });
    }

    updateFormProgress();

    form.addEventListener("submit", function (event) {
        if (form.dataset.submitted === "true") {
            event.preventDefault();
            return;
        }

        form.querySelectorAll('input[inputmode="numeric"]').forEach(function (input) {
            input.value = normalizeDigits(input.value);
        });

        var submitButton = form.querySelector("[data-submit-button]");
        form.dataset.submitted = "true";

        if (submitButton) {
            submitButton.textContent = submitButton.dataset.submittingText || "در حال ثبت اطلاعات...";
            submitButton.disabled = true;
        }
    });
})();
