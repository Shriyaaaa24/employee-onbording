const OnboardAuth = (() => {
  const demoAccounts = {
    'hr@cedar.example': { password: 'OnboardDemo!24', role: 'hr' },
    'admin@onboard.example': { password: 'OnboardAdmin!24', role: 'admin' }
  };

  function email(value) { return value.trim().toLowerCase(); }
  function name(value) { return value.trim().replace(/\s+/g, ' '); }

  async function credential(password, salt = crypto.getRandomValues(new Uint8Array(16))) {
    const key = await crypto.subtle.importKey('raw', new TextEncoder().encode(password), 'PBKDF2', false, ['deriveBits']);
    const bits = await crypto.subtle.deriveBits({ name: 'PBKDF2', salt, iterations: 120_000, hash: 'SHA-256' }, key, 256);
    return { salt: Array.from(salt), hash: Array.from(new Uint8Array(bits)) };
  }

  async function matches(password, stored) {
    const trial = await credential(password, Uint8Array.from(stored.salt));
    return stored.hash.every((byte, index) => byte === trial.hash[index]);
  }

  function offerFor(hires, request) {
    return hires.find(person => email(person.email) === request.email && person.offer !== 'Not issued');
  }

  function offerMatches(offer, request) {
    return Boolean(offer && name(offer.name).normalize('NFC').toLowerCase() === name(request.name).normalize('NFC').toLowerCase());
  }

  return { demoAccounts, email, name, credential, matches, offerFor, offerMatches };
})();
