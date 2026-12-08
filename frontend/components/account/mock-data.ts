// MOCK: substituir pela API. Preferências demonstrativas; alterações ficam apenas nesta tela.
export const MOCK_PRIVACY_DEFAULTS = [
  { id: "data", label: "Coleta de dados", description: "Permitir que os dados do perfil e da avaliação sejam armazenados para certificação.", enabled: true }, // MOCK: substituir pela API
  { id: "ai", label: "Uso de IA", description: "Permitir que a IA analise os materiais profissionais enviados e as respostas da avaliação.", enabled: true }, // MOCK: substituir pela API
  { id: "certificate", label: "Certificado público", description: "Qualquer pessoa com o link de verificação pode confirmar o status do certificado.", enabled: true }, // MOCK: substituir pela API
  { id: "name", label: "Nome visível no certificado", description: "Exibir seu nome completo no certificado público.", enabled: true }, // MOCK: substituir pela API
] as const;

// MOCK: substituir pela API. Grade decorativa, não é um QR Code escaneável.
export const MOCK_QR_PATTERN = [
  "11111110010111111",
  "10000010110100001",
  "10111010100101101",
  "10111010010101101",
  "10111010110101101",
  "10000010100100001",
  "11111110101011111",
  "00000000110100000",
  "10101111101011010",
  "01110100111100101",
  "11001011100111010",
  "00000000101101001",
  "11111110110010111",
  "10000010001100100",
  "10111010111011101",
  "10111010010001010",
  "11111110101111101",
];
