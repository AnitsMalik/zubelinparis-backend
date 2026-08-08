// Dual CommonJS & ES Module dynamic launcher for Hostinger Passenger compatibility
import('./src/index.js').catch((err) => {
  console.error('Failed to import backend ESM module:', err);
});
