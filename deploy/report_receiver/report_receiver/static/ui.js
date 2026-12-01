(function () {
  function initDateFilter() {
    var input = document.getElementById("patrol-date");
    if (!input || !input.form) {
      return;
    }
    input.addEventListener("change", function () {
      if (input.value) {
        input.form.submit();
      }
    });
  }

  function initReportModal() {
    var modal = document.getElementById("report-modal");
    if (!modal) {
      return;
    }
    var frame = document.getElementById("report-modal-frame");
    var titleEl = document.getElementById("report-modal-title");
    var openTab = document.getElementById("report-modal-open-tab");
    if (!frame || !titleEl) {
      return;
    }

    var currentUrl = "";

    function openModal(url, title) {
      currentUrl = url;
      titleEl.textContent = title || "巡检报告";
      if (openTab) {
        openTab.href = url;
      }
      frame.src = url;
      modal.hidden = false;
      modal.setAttribute("aria-hidden", "false");
      document.body.classList.add("modal-open");
    }

    function closeModal() {
      modal.hidden = true;
      modal.setAttribute("aria-hidden", "true");
      document.body.classList.remove("modal-open");
      frame.src = "about:blank";
      currentUrl = "";
    }

    document.querySelectorAll(".btn-view-modal").forEach(function (btn) {
      btn.addEventListener("click", function (e) {
        e.preventDefault();
        var url = btn.getAttribute("data-report-url");
        if (!url) {
          return;
        }
        var title = btn.getAttribute("data-report-title") || "巡检报告";
        openModal(url, title);
      });
    });

    modal.querySelectorAll("[data-close]").forEach(function (el) {
      el.addEventListener("click", closeModal);
    });

    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && !modal.hidden) {
        closeModal();
      }
    });
  }

  initDateFilter();
  initReportModal();
})();
