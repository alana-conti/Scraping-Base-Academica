// Minúsculas e sem acentos, para buscas "contém"
export const foldText = (s) => String(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
