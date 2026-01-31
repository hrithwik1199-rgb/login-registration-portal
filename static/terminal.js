document.addEventListener("DOMContentLoaded", () => {

    document.querySelectorAll("[data-terminal]").forEach(el => {

        const text = el.textContent.trim();
        const speed = 160;          // typing speed
        const pauseAfter = 2000;    // 2s pause before restart

        const cursor = document.createElement("span");
        cursor.className = "terminal-cursor";
        cursor.textContent = "_";

        function startTyping() {
            el.textContent = "";
            el.appendChild(cursor);

            let i = 0;

            function type() {
                if (i < text.length) {
                    el.insertBefore(
                        document.createTextNode(text.charAt(i)),
                        cursor
                    );
                    i++;
                    setTimeout(type, speed);
                } else {
                    // pause, then restart
                    setTimeout(startTyping, pauseAfter);
                }
            }

            type();
        }

        startTyping();
    });

});
