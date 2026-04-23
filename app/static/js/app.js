document.addEventListener("DOMContentLoaded", () => {
    const resumeInput = document.querySelector(".file-input");
    const filenameLabel = document.getElementById("resume-file-name");
    const results = document.getElementById("results");

    if (resumeInput && filenameLabel) {
        resumeInput.addEventListener("change", () => {
            const file = resumeInput.files && resumeInput.files[0];
            filenameLabel.textContent = file ? file.name : "Choose a PDF resume";
        });
    }

    if (results) {
        results.scrollIntoView({ behavior: "smooth", block: "start" });
    }
});
