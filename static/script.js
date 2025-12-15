document.addEventListener("DOMContentLoaded", () => {
  // Easy selector
  const $ = (id) => document.getElementById(id);

  // Elements from your HTML
  const dropzone = $("dropzone");
  const fileInput = $("fileInput");
  const thumbs = $("thumbsContainer");

  const btnSingle = $("btnPredictSingle");
  const btnBatch = $("btnPredictBatch");

  const previewSection = $("previewSection");
  const inputPreview = $("inputPreview");
  const singleResult = $("singleResult");

  const loadingBlock = $("loadingBlock");
  const loadingText = $("loadingText");

  const resultInfo = $("resultInfo");
  const resultsBlock = $("resultsBlock");
  const statsBlock = $("statsBlock");
  const statCM = $("statCM");
  const statM = $("statM");

  const cameraSection = $("cameraSection");
  const cameraStream = $("cameraStream");
  const cameraCanvas = $("cameraCanvas");
  const captureBtn = $("captureBtn");
  const stopCamBtn = $("stopCamBtn");
  const closeCamBtn = $("closeCamBtn");

  const openCamBtn = $("openCamBtn");

  let selectedFiles = [];
  let stream = null;

  // -------------------------------------------------------------
  // Helpers
  // -------------------------------------------------------------
  function showLoading(msg) {
    loadingText.innerText = msg;
    loadingBlock.style.display = "block";
  }

  function hideLoading() {
    loadingBlock.style.display = "none";
  }

  function updateButtons() {
    btnSingle.disabled = selectedFiles.length !== 1;
    btnBatch.disabled = selectedFiles.length === 0;
  }

  function renderThumbnails() {
    thumbs.innerHTML = "";

    if (selectedFiles.length === 0) {
      thumbs.innerHTML = "<div style='color:#666;font-size:13px'>No images selected.</div>";
      inputPreview.src = "";
      return;
    }

    inputPreview.src = selectedFiles[0].url;

    selectedFiles.forEach((obj) => {
      const box = document.createElement("div");
      box.style.cssText =
        "width:88px;border:1px solid #ddd;border-radius:6px;overflow:hidden;background:#fff;";

      const img = document.createElement("img");
      img.src = obj.url;
      img.style.cssText = "width:100%;height:64px;object-fit:cover;";

      const del = document.createElement("button");
      del.innerText = "Hapus";
      del.style.cssText = "width:100%;padding:4px;cursor:pointer;";
      del.onclick = () => {
        URL.revokeObjectURL(obj.url);
        selectedFiles = selectedFiles.filter((x) => x !== obj);
        renderThumbnails();
        updateButtons();
      };

      box.appendChild(img);
      box.appendChild(del);
      thumbs.appendChild(box);
    });
  }

  async function upload(url, formData, onProgress) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", url);
      xhr.responseType = "arraybuffer";

      xhr.upload.onprogress = (e) => {
        if (onProgress && e.lengthComputable) {
          onProgress(Math.round((e.loaded / e.total) * 100));
        }
      };

      xhr.onload = () => resolve({ xhr, buffer: xhr.response });
      xhr.onerror = () => reject("Network error");

      xhr.send(formData);
    });
  }

    function showToast(msg) {
      const t = document.getElementById("toast");
      t.innerText = msg;
      t.classList.add("show");

      setTimeout(() => {
        t.classList.remove("show");
      }, 1800);
    }

  // -------------------------------------------------------------
  // DROPZONE + FILE INPUT
  // -------------------------------------------------------------
  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("dragover");
  });
  dropzone.addEventListener("dragleave", () => {
    dropzone.classList.remove("dragover");
  });
  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
    addFiles(e.dataTransfer.files);
  });

  dropzone.onclick = () => fileInput.click();

  function addFiles(files) {
    Array.from(files).forEach((f) => {
      selectedFiles.push({
        file: f,
        url: URL.createObjectURL(f),
      });
    });
    renderThumbnails();
    updateButtons();
  }

  fileInput.onchange = (e) => {
    addFiles(e.target.files);
    fileInput.value = "";
  };

  // -------------------------------------------------------------
  // PREDICT SINGLE
  // -------------------------------------------------------------
  btnSingle.onclick = async () => {
    if (selectedFiles.length !== 1) return;

    const f = selectedFiles[0].file;
    const fd = new FormData();
    fd.append("file", f);

    showLoading("Uploading...");

    const { xhr, buffer } = await upload("/predict", fd, (p) => {
      loadingText.innerText = `Uploading ${p}%`;
    });

    hideLoading();

    const blob = new Blob([buffer], { type: "image/jpeg" });
    singleResult.src = URL.createObjectURL(blob);

    const cm = parseFloat(xhr.getResponseHeader("X-Crack-Length-CM") || "0");
    const m = parseFloat(xhr.getResponseHeader("X-Crack-Length-M") || "0");

    resultInfo.innerText = `${cm.toFixed(2)} cm | ${m.toFixed(3)} m`;
    statCM.innerText = cm.toFixed(2);
    statM.innerText = m.toFixed(3);

    resultsBlock.style.display = "block";
    statsBlock.style.display = "grid";
  };

  // -------------------------------------------------------------
  // BATCH
  // -------------------------------------------------------------
  btnBatch.onclick = async () => {
    if (selectedFiles.length === 0) return;

    showLoading("Uploading batch...");

    const fd = new FormData();
    selectedFiles.forEach((obj) => fd.append("files", obj.file));

    const { buffer } = await upload("/predict/batch", fd, (p) => {
      loadingText.innerText = `Uploading ${p}%`;
    });

    hideLoading();

    const blob = new Blob([buffer], { type: "application/zip" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "results.zip";
    a.click();
  };

  // -------------------------------------------------------------
  // CAMERA (FIXED + SUPER COMPATIBLE VERSION)
  // -------------------------------------------------------------
  openCamBtn.addEventListener("click", async () => {
    previewSection.style.display = "none";
    cameraSection.style.display = "block";

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      alert("Browser tidak mendukung kamera.");
      return;
    }

    // Default attempt (non strict)
    let constraints = {
      video: { facingMode: "environment",
      width: { ideal: 2312 },
      height: { ideal: 1736 }
     },
      audio: false
    };

    try {
      console.log("Trying facingMode environment...");
      stream = await navigator.mediaDevices.getUserMedia(constraints);

    } catch (err1) {
      console.warn("facingMode failed:", err1);

      try {
        const devices = await navigator.mediaDevices.enumerateDevices();
        const videoDevices = devices.filter(d => d.kind === "videoinput");

        console.log("Video Inputs:", videoDevices);

        let backCam = videoDevices.find(d =>
          /back|rear|environment/i.test(d.label)
        );

        if (!backCam && videoDevices.length > 1) {
          backCam = videoDevices[videoDevices.length - 1];
        }

        if (!backCam) throw new Error("No back camera found");

        console.log("Using deviceId:", backCam.deviceId);

        stream = await navigator.mediaDevices.getUserMedia({
          video: { deviceId: backCam.deviceId },
          audio: false
        });

      } catch (err2) {
        console.warn("deviceId mode failed:", err2);

        try {
          stream = await navigator.mediaDevices.getUserMedia({
            video: true,
            audio: false
          });
        } catch (err3) {
          alert("Tidak bisa membuka kamera: " + err3.message);
          cameraSection.style.display = "none";
          previewSection.style.display = "block";
          return;
        }
      }
    }

    cameraStream.srcObject = stream;
    try { await cameraStream.play(); } catch (e) { console.log("play err:", e); }
  });

  // Stop camera
  closeCamBtn.addEventListener("click", stopCamera);
  stopCamBtn.addEventListener("click", stopCamera);

  function stopCamera() {
    try {
      if (stream) {
        stream.getTracks().forEach((t) => t.stop());
        stream = null;
      }
    } catch (e) {
      console.warn("Error stopping camera stream:", e);
    }
    cameraSection.style.display = "none";
    previewSection.style.display = "block";
  }

  // -------------------------------------------------------------
  // CAPTURE IMAGE FROM CAMERA
  // -------------------------------------------------------------
  captureBtn.addEventListener("click", () => {
    if (!stream) return;

    const video = cameraStream;
    const canvas = cameraCanvas;
    const ctx = canvas.getContext("2d");

    // Sesuaikan resolusi canvas dengan ukuran video
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;

    // Gambar frame video ke canvas
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

    // Convert canvas → Blob → File
    canvas.toBlob((blob) => {

      const file = new File([blob], `capture_${Date.now()}.jpg`, { type: "image/jpeg" });
      const url = URL.createObjectURL(file);

      // 👉 PERBEDAAN UTAMA: push, bukan replace
      selectedFiles.push({
        file,
        url
      });

      renderThumbnails();
      updateButtons();

      showToast("Foto berhasil di-capture!");
      // Optional alert (bisa dihapus agar smooth)
      // alert("Foto berhasil di-capture!");

    }, "image/jpeg", 0.9);
  });

  document.querySelectorAll(".collapsible").forEach(box => {
  const header = box.querySelector(".collapsible-header");

  header.addEventListener("click", () => {
    box.classList.toggle("open");
  });
});

const thresholdInput = document.getElementById("thresholdInput");
const thresholdValue = document.getElementById("thresholdValue");

thresholdInput.addEventListener("input", () => {
    thresholdValue.textContent = thresholdInput.value;
});

fetch("/get_conf")
  .then(res => res.json())
  .then(data => {
      thresholdInput.value = data.setconf;
      thresholdValue.textContent = data.setconf;
  });

document.getElementById("btnUpdateThreshold").addEventListener("click", () => {
    const value = parseFloat(thresholdInput.value);

    fetch("/set_conf", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ setconf: value })
    })
    .then(res => res.json())
    .then(data => {
        console.log("Threshold updated:", data);
        alert("SETCONF updated to: " + data.new_value);
    });
});

  // Init UI
  renderThumbnails();
  updateButtons();
});
