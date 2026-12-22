/**
 * Sombra do Holofote — Captura de Leads (Nome, E-mail, WhatsApp) para Google Sheets
 *
 * COMO CONFIGURAR (2 minutos, 100% grátis):
 * 1. Crie uma Planilha nova no Google Sheets (ex.: "Leads - Sombra do Holofote").
 * 2. Na linha 1, coloque os cabeçalhos: Data/Hora | Nome | E-mail | WhatsApp | Origem
 * 3. No menu da planilha, clique em: Extensões -> Apps Script.
 * 4. Apague o código padrão, cole este arquivo inteiro e clique em Salvar.
 * 5. Clique em "Implantar" -> "Nova implantação":
 *      - Tipo: App da Web
 *      - Executar como: Eu (sua conta Google)
 *      - Quem pode acessar: Qualquer pessoa
 * 6. Clique em "Implantar", autorize o acesso e COPIE a URL gerada (https://script.google.com/macros/s/.../exec).
 * 7. Abra o arquivo index.html e cole essa URL na constante LEAD_WEBHOOK_URL.
 */
function doPost(e) {
  try {
    var sheet = SpreadsheetApp.getActiveSpreadsheet().getActiveSheet();
    var data = JSON.parse(e.postData.contents);
    var now = Utilities.formatDate(new Date(), "America/Sao_Paulo", "dd/MM/yyyy HH:mm:ss");

    sheet.appendRow([
      now,
      data.name || "",
      data.email || "",
      data.whatsapp || "",
      data.source || "Site Oficial"
    ]);

    return ContentService
      .createTextOutput(JSON.stringify({ status: "ok" }))
      .setMimeType(ContentService.MimeType.JSON);
  } catch (err) {
    return ContentService
      .createTextOutput(JSON.stringify({ status: "error", message: String(err) }))
      .setMimeType(ContentService.MimeType.JSON);
  }
}
