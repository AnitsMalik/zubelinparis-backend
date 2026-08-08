// CommonJS entry point for Hostinger Phusion Passenger
(async () => {
  try {
    await import('./src/index.js');
  } catch (err) {
    console.error('Failed to import backend ESM module:', err);
  }
})();
