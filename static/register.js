document.addEventListener("DOMContentLoaded", () => {

    const password = document.getElementById("password");
    const confirm = document.getElementById("confirm_password");
    const submitBtn = document.getElementById("submitBtn");

    const rules = {
        length: document.getElementById("rule-length"),
        lower: document.getElementById("rule-lower"),
        upper: document.getElementById("rule-upper"),
        number: document.getElementById("rule-number"),
        special: document.getElementById("rule-special"),
        match: document.getElementById("rule-match")
    };

    /* ================= EYE TOGGLE (SAME AS LOGIN) ================= */
    document.querySelectorAll(".toggle-password").forEach(btn => {
        btn.addEventListener("click", () => {
            const input = document.getElementById(btn.dataset.target);
            const hidden = input.type === "password";

            input.type = hidden ? "text" : "password";

            btn.innerHTML = hidden
                ? `<svg viewBox="0 0 24 24" fill="none">
                        <path d="M1 1l22 22" stroke="currentColor" stroke-width="2"/>
                        <path d="M1 12s4-7 11-7c2.5 0 4.7.7 6.4 1.7" stroke="currentColor" stroke-width="2"/>
                        <path d="M1 12s4 7 11 7c2.5 0 4.7-.7 6.4-1.7" stroke="currentColor" stroke-width="2"/>
                   </svg>`
                : `<svg viewBox="0 0 24 24" fill="none">
                        <path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z"
                              stroke="currentColor" stroke-width="2"/>
                        <circle cx="12" cy="12" r="3"
                                stroke="currentColor" stroke-width="2"/>
                   </svg>`;
        });
    });

    /* ================= PASSWORD RULES ================= */
    function validate() {
        const v = password.value;

        const checks = {
            length: v.length >= 8,
            lower: /[a-z]/.test(v),
            upper: /[A-Z]/.test(v),
            number: /[0-9]/.test(v),
            special: /[!@#$%^&*()_+\-=[\]{};':"\\|,.<>/?]/.test(v),
            match: v && v === confirm.value
        };

        let passed = 0;

        for (const key in rules) {
            rules[key].classList.remove("valid");
            if (checks[key]) {
                rules[key].classList.add("valid");
                passed++;
            }
        }

        submitBtn.disabled = passed !== 6;
    }

    password.addEventListener("input", validate);
    confirm.addEventListener("input", validate);
});
