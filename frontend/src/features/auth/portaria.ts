/**
 * Quem pode entrar sem token (ADR-008).
 *
 * O app inteiro fica atras de uma unica porta: sem token, `App.tsx` mostra o
 * login e o roteador nem chega a rodar. Isso deixava a tela do celular
 * inalcancavel por convite - o professor recebia um formulario de senha.
 *
 * Esta funcao abre UMA excecao, e o mais estreita possivel: a rota `/celular`
 * com um convite na URL. Qualquer outro caminho continua na porta.
 *
 * Isto e conveniencia, nao seguranca. A fronteira de verdade e a API, que so
 * aceita o convite em duas rotas e recusa em todas as outras - com teste
 * afirmando isso. Mesmo que alguem force esta funcao a devolver `true`, nao ha
 * dado atras dela.
 */
export function abrirSemLogin(caminho: string, busca: string): boolean {
  // Duas rotas, e so estas duas:
  //   /celular  - aponta a camera e ve as caixas (convite do playground)
  //   /entrar   - cria a propria conta a partir do convite do QR
  // Qualquer outra continua na porta.
  if (caminho !== "/celular" && caminho !== "/entrar") return false;
  // So a PRESENCA do convite; validar assinatura aqui seria teatro, porque o
  // navegador nao tem a chave. Quem valida e o servidor.
  return new URLSearchParams(busca).get("c") !== null;
}
