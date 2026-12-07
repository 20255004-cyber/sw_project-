(() => {
  const entryForm = document.getElementById("entry-form");
  const exitForm = document.getElementById("exit-form");

  const setMessage = (element, message) => {
    if (element) {
      element.textContent = message;
    }
  };

  const updateEntryMethod = () => {
    const method = document.getElementById("entry-method");
    const plateField = document.getElementById("entry-plate");
    const qrField = document.getElementById("entry-qr");
    const plateContainer = document.getElementById("plate-entry-field");
    const qrContainer = document.getElementById("qr-entry-field");
    if (!method || !plateField || !qrField || !plateContainer || !qrContainer) {
      return;
    }
    const usesPlate = method.value === "plate";
    plateField.disabled = !usesPlate;
    plateField.required = usesPlate;
    qrField.disabled = usesPlate;
    qrField.required = !usesPlate;
    plateContainer.hidden = !usesPlate;
    qrContainer.hidden = usesPlate;
    if (usesPlate) {
      qrField.value = "";
    } else {
      plateField.value = "";
    }
  };

  const showError = (element, message) => {
    if (!element) {
      return;
    }
    element.hidden = false;
    element.className = "gate-result error";
    element.textContent = message;
  };

  const showDecision = (element, decision) => {
    if (!element) {
      return;
    }
    const granted = decision.allowed;
    element.hidden = false;
    element.className = `gate-result ${granted ? "granted" : "denied"}`;
    while (element.firstChild) {
      element.removeChild(element.firstChild);
    }
    const heading = document.createElement("h3");
    heading.textContent = granted ? "Access granted" : "Access denied";
    const reason = document.createElement("p");
    reason.textContent = decision.reason;
    const authType = document.createElement("p");
    authType.textContent = `Authorization type: ${decision.auth_type || "Not available"}`;
    const latency = document.createElement("p");
    latency.textContent = Number.isFinite(decision.latency_ms)
      ? `Execution latency: ${decision.latency_ms.toFixed(2)} ms`
      : "Execution latency: Not available";
    const barrier = document.createElement("p");
    barrier.textContent = `Barrier state: ${decision.barrier_state || "UNKNOWN"}`;
    element.append(heading, reason, authType, latency, barrier);
  };

  const readJson = async (response) => {
    try {
      return await response.json();
    } catch (error) {
      throw new Error("The Gate API returned an unreadable response.");
    }
  };

  const submitRequest = async (form, endpoint, payload, resultElement, button) => {
    button.disabled = true;
    form.setAttribute("aria-busy", "true");
    setMessage(resultElement, "Request in progress.");
    resultElement.hidden = false;
    resultElement.className = "gate-result";
    try {
      const response = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        cache: "no-store",
      });
      const data = await readJson(response);
      if (
        (response.status === 200 || response.status === 403) &&
        data &&
        typeof data.allowed === "boolean" &&
        typeof data.reason === "string"
      ) {
        showDecision(resultElement, data);
        return;
      }
      const message =
        data && typeof data.reason === "string"
          ? data.reason
          : "The Gate request could not be completed.";
      showError(resultElement, message);
    } catch (error) {
      showError(
        resultElement,
        error instanceof Error
          ? error.message
          : "The Gate request could not be completed.",
      );
    } finally {
      button.disabled = false;
      form.removeAttribute("aria-busy");
      const qrInput = form.querySelector('[name="qr_token"]');
      if (qrInput) {
        qrInput.value = "";
      }
    }
  };

  if (entryForm) {
    const method = document.getElementById("entry-method");
    method.addEventListener("change", updateEntryMethod);
    updateEntryMethod();
    entryForm.addEventListener("submit", (event) => {
      event.preventDefault();
      const submitButton = entryForm.querySelector('button[type="submit"]');
      const result = document.getElementById("entry-result");
      const zoneId = Number(document.getElementById("entry-zone").value);
      const authMethod = method.value;
      const plateNumber = document.getElementById("entry-plate").value.trim();
      const qrToken = document.getElementById("entry-qr").value;
      if (!Number.isSafeInteger(zoneId) || zoneId < 1) {
        showError(result, "Select a valid parking zone.");
        return;
      }
      if (authMethod === "plate" && !plateNumber) {
        showError(result, "Enter a vehicle plate.");
        return;
      }
      if (authMethod === "qr" && !qrToken) {
        showError(result, "Enter a fictional test QR token.");
        return;
      }
      const payload = { zone_id: zoneId };
      if (authMethod === "plate") {
        payload.plate_number = plateNumber;
      } else {
        payload.qr_token = qrToken;
      }
      void submitRequest(
        entryForm,
        "/api/gate/entry",
        payload,
        result,
        submitButton,
      );
    });
  }

  if (exitForm) {
    exitForm.addEventListener("submit", (event) => {
      event.preventDefault();
      const submitButton = exitForm.querySelector('button[type="submit"]');
      const result = document.getElementById("exit-result");
      const plateNumber = document.getElementById("exit-plate").value.trim();
      const zoneId = Number(document.getElementById("exit-zone").value);
      if (!plateNumber) {
        showError(result, "Enter a vehicle plate.");
        return;
      }
      if (!Number.isSafeInteger(zoneId) || zoneId < 1) {
        showError(result, "Select a valid parking zone.");
        return;
      }
      void submitRequest(
        exitForm,
        "/api/gate/exit",
        { plate_number: plateNumber, zone_id: zoneId },
        result,
        submitButton,
      );
    });
  }
})();
