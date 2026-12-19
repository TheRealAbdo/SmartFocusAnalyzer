let pdfFile = null;
let pageNumber = 1;

async function openPdf(file) {
  if (!file || file.type !== 'application/pdf') {
    document.getElementById('pdf-name').textContent = 'Please choose a PDF file.';
    return;
  }
  const data = new Uint8Array(await file.arrayBuffer());
  pdfFile = await pdfjsLib.getDocument({ data: data }).promise;
  document.getElementById('pdf-name').textContent = file.name;
  document.getElementById('pdf-empty').style.display = 'none';
  document.getElementById('pdf-canvas').style.display = 'block';
  pageNumber = 1;
  showPage();
}

async function showPage() {
  const page = await pdfFile.getPage(pageNumber);
  const areaWidth = document.getElementById('pdf-area').clientWidth - 40;
  const scale = Math.min(2, areaWidth / page.getViewport({ scale: 1 }).width);
  const viewport = page.getViewport({ scale: scale });
  const canvas = document.getElementById('pdf-canvas');
  canvas.width = viewport.width;
  canvas.height = viewport.height;
  await page.render({ canvasContext: canvas.getContext('2d'), viewport: viewport }).promise;
  document.getElementById('pdf-page').textContent = 'Page ' + pageNumber + ' / ' + pdfFile.numPages;
  document.getElementById('pdf-prev').disabled = pageNumber <= 1;
  document.getElementById('pdf-next').disabled = pageNumber >= pdfFile.numPages;
  document.getElementById('pdf-area').scrollTop = 0;
}

function nextPage() {
  if (pdfFile && pageNumber < pdfFile.numPages) { pageNumber += 1; showPage(); }
}

function previousPage() {
  if (pdfFile && pageNumber > 1) { pageNumber -= 1; showPage(); }
}

function startPdfReader(workerUrl) {
  pdfjsLib.GlobalWorkerOptions.workerSrc = workerUrl;
  document.getElementById('pdf-file').addEventListener('change', function (e) { openPdf(e.target.files[0]); });
  document.getElementById('pdf-next').addEventListener('click', nextPage);
  document.getElementById('pdf-prev').addEventListener('click', previousPage);
  document.addEventListener('keydown', function (e) {
    if (e.key === 'ArrowRight' || e.key === 'PageDown') nextPage();
    if (e.key === 'ArrowLeft' || e.key === 'PageUp') previousPage();
  });
}
