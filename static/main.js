document.addEventListener('DOMContentLoaded', () => {
  const btn = document.getElementById('btnCheck');
  const btnDownload = document.getElementById('btnDownload');
  const input = document.getElementById('inputText');
  const output = document.getElementById('corrected');
  const reportDiv = document.getElementById('report');
  const emailInput = document.getElementById('email');

  btn.addEventListener('click', async () => {
    const text = input.value;
    const email = emailInput.value || null;

    if (!text.trim()) {
      alert('Le texte est vide.');
      return;
    }

    btn.disabled = true;
    btn.innerText = 'Correction en cours...';

    try {
      const resp = await fetch('/api/check', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({text, email})
      });
      const data = await resp.json();
      if (resp.ok) {
        output.textContent = data.corrected;
        reportDiv.textContent = `Problèmes détectés: ${data.issues_count}\n\n` + data.report.map((r, idx) => {
          return `${idx+1}. ${r.message}\n   Suggest: ${r.replacements.join(', ')}\n   Context: ${r.context}\n`;
        }).join('\n');

        btnDownload.disabled = false;
        btnDownload.onclick = () => downloadCorrected(data.corrected);
        if (data.email_status) {
          reportDiv.textContent += `\n\nEmail status: ${data.email_status}` + (data.email_error ? `\nError: ${data.email_error}` : '');
        }
      } else {
        alert(data.error || 'Erreur serveur');
      }
    } catch (e) {
      alert('Erreur: ' + e.message);
    } finally {
      btn.disabled = false;
      btn.innerText = 'Corriger';
    }
  });

  function downloadCorrected(text) {
    const filename = 'corrected_report.txt';
    fetch('/api/download', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({corrected: text, filename})
    }).then(r => r.blob()).then(blob => {
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    });
  }
});
