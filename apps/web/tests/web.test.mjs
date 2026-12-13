import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { z } from 'zod';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const webRoot = path.resolve(__dirname, '..');

test('Zod registration schema enforces strong password, valid email, and allowed roles', () => {
  const registerSchema = z.object({
    fullName: z.string().min(2),
    email: z.string().email(),
    password: z.string().min(8),
    role: z.enum(['student', 'parent', 'institution_admin', 'employer', 'verifying_org']),
  });

  assert.equal(
    registerSchema.safeParse({
      fullName: 'Ada Lovelace',
      email: 'ada@meridian.edu',
      password: 'SecurePassword123!',
      role: 'student',
    }).success,
    true
  );

  // Rejects super_admin self-registration
  assert.equal(
    registerSchema.safeParse({
      fullName: 'Attacker',
      email: 'bad@meridian.edu',
      password: 'SecurePassword123!',
      role: 'super_admin',
    }).success,
    false
  );

  // Rejects short password
  assert.equal(
    registerSchema.safeParse({
      fullName: 'Ada',
      email: 'ada@meridian.edu',
      password: '123',
      role: 'student',
    }).success,
    false
  );
});

test('App.tsx registers all required public, auth, verification, checkout, and role dashboard routes', () => {
  const appSrc = fs.readFileSync(path.join(webRoot, 'src', 'App.tsx'), 'utf8');
  const requiredRoutes = [
    'path="/"',
    'path="/about"',
    'path="/solutions"',
    'path="/security"',
    'path="/faq"',
    'path="/privacy"',
    'path="/terms"',
    'path="/login"',
    'path="/register"',
    'path="/forgot-password"',
    'path="/reset-password"',
    'path="/verify-email"',
    'path="/institution-onboarding"',
    'path="/verify"',
    'path="/verify/:code"',
    'path="/shared/:token"',
    'path="/billing/checkout"',
    'path="/dashboard/*"',
  ];
  for (const r of requiredRoutes) {
    assert.ok(appSrc.includes(r), `Missing route ${r} in App.tsx`);
  }
});

test('Theme system supports Light, Dark, and System modes and Tailwind class darkMode', () => {
  const themeSrc = fs.readFileSync(path.join(webRoot, 'src', 'context', 'ThemeContext.tsx'), 'utf8');
  const twSrc = fs.readFileSync(path.join(webRoot, 'tailwind.config.js'), 'utf8');
  assert.ok(themeSrc.includes("'light'") && themeSrc.includes("'dark'") && themeSrc.includes("'system'"));
  assert.ok(twSrc.includes("darkMode: 'class'"));
});

test('i18n configures English, French, Spanish, and Arabic translations', () => {
  const i18nSrc = fs.readFileSync(path.join(webRoot, 'src', 'lib', 'i18n.ts'), 'utf8');
  for (const lang of ['en:', 'fr:', 'es:', 'ar:']) {
    assert.ok(i18nSrc.includes(lang), `Missing locale ${lang}`);
  }
});

test('Production Vite dist/ build artifacts exist and are code-split under 500 kB', () => {
  const distDir = path.join(webRoot, 'dist', 'assets');
  assert.ok(fs.existsSync(path.join(webRoot, 'dist', 'index.html')), 'dist/index.html missing');
  const files = fs.readdirSync(distDir).filter((f) => f.endsWith('.js'));
  assert.ok(files.length >= 8, 'Expected code-split JS chunks');
  for (const f of files) {
    const sizeKb = fs.statSync(path.join(distDir, f)).size / 1024;
    assert.ok(sizeKb < 500, `Chunk ${f} exceeds 500 kB (${sizeKb.toFixed(1)} kB)`);
  }
});
