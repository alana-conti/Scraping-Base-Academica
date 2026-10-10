// Helpers de autenticação — AuthContext lê `token` + `user` do localStorage no mount.
export const ADMIN_USER = { id: 1, username: 'admin', email: 'admin@test.com', role: 'admin' };
export const READER_USER = { id: 2, username: 'leitor', email: 'leitor@test.com', role: 'leitor' };

export async function loginAs(page, user = READER_USER) {
  await page.addInitScript(
    ({ token, userData }) => {
      window.localStorage.setItem('token', token);
      window.localStorage.setItem('user', JSON.stringify(userData));
    },
    { token: 'e2e-token', userData: user }
  );
}

export async function logout(page) {
  await page.evaluate(() => window.localStorage.clear());
}
