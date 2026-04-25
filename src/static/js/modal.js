(function () {
  class AppModal {
    constructor(element) {
      this.element = element;
      this.dialog = element.querySelector("[data-modal-dialog]");
      this.closeButtons = element.querySelectorAll("[data-modal-close]");
      this.isOpen = false;

      this.handleBackdropClick = this.handleBackdropClick.bind(this);
      this.handleKeydown = this.handleKeydown.bind(this);

      this.closeButtons.forEach((button) => {
        button.addEventListener("click", () => this.close());
      });

      this.element.addEventListener("click", this.handleBackdropClick);
    }

    open() {
      if (this.isOpen) {
        return;
      }

      this.isOpen = true;
      this.element.classList.remove("hidden");
      document.body.classList.add("overflow-hidden");
      document.addEventListener("keydown", this.handleKeydown);
    }

    close() {
      if (!this.isOpen) {
        return;
      }

      this.isOpen = false;
      this.element.classList.add("hidden");
      document.body.classList.remove("overflow-hidden");
      document.removeEventListener("keydown", this.handleKeydown);
    }

    handleBackdropClick(event) {
      if (!this.dialog || this.dialog.contains(event.target)) {
        return;
      }

      this.close();
    }

    handleKeydown(event) {
      if (event.key === "Escape") {
        this.close();
      }
    }
  }

  const registry = new Map();

  function getModal(selector) {
    if (!selector) {
      return null;
    }

    if (registry.has(selector)) {
      return registry.get(selector);
    }

    const element = document.querySelector(selector);
    if (!element) {
      return null;
    }

    const modal = new AppModal(element);
    registry.set(selector, modal);
    return modal;
  }

  function initTriggers() {
    document.querySelectorAll("[data-modal-target]").forEach((trigger) => {
      if (trigger.dataset.modalBound === "true") {
        return;
      }

      trigger.dataset.modalBound = "true";
      trigger.addEventListener("click", () => {
        const modal = getModal(trigger.dataset.modalTarget);
        if (modal) {
          modal.open();
        }
      });
    });
  }

  document.addEventListener("DOMContentLoaded", initTriggers);

  window.AppModal = {
    get: getModal,
    initTriggers,
  };
})();
