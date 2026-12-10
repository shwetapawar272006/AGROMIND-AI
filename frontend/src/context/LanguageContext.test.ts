import { describe, expect, it } from 'vitest';
import { translatePhrase } from './LanguageContext';
import { STATIC_ENGLISH_PHRASES } from '../i18n/staticPhrases';

describe('central language dictionary', () => {
  it('returns the source wording in English', () => {
    expect(translatePhrase('Sign In', 'en')).toBe('Sign In');
  });

  it.each([
    ['hi', 'साइन इन'],
    ['kn', 'ಸೈನ್ ಇನ್'],
    ['mr', 'साइन इन'],
  ] as const)('translates common actions to %s', (language, expected) => {
    expect(translatePhrase('Sign In', language)).toBe(expected);
  });

  it.each([
    ['hi', 'मृदा परीक्षण'],
    ['kn', 'ಮಣ್ಣು ಪರೀಕ್ಷೆ'],
    ['mr', 'मृदा परीक्षण'],
  ] as const)('translates agriculture terminology to %s', (language, expected) => {
    expect(translatePhrase('Soil testing', language)).toBe(expected);
  });

  it('preserves farmer supplied text and technical identifiers', () => {
    expect(translatePhrase('My field note: irrigate after rainfall', 'hi')).toBe('My field note: irrigate after rainfall');
    expect(translatePhrase('SMP-12AB34', 'kn')).toBe('SMP-12AB34');
  });

  it('translates dynamic interface messages while preserving QR identifiers', () => {
    expect(translatePhrase('Verified QR for SMP-12AB34 · In Transit', 'kn')).toBe('QR ಪರಿಶೀಲಿಸಲಾಗಿದೆ · SMP-12AB34 · ಸಾಗಣೆಯಲ್ಲಿದೆ');
    expect(translatePhrase('Synchronized 2 queued offline record(s) with server.', 'mr')).toBe('सर्व्हरसह 2 ऑफलाइन नोंदी समक्रमित केल्या.');
  });

  it('translates dynamic dashboard navigation, crop values, and API caveats', () => {
    expect(translatePhrase('Central AI Plan', 'hi')).toBe('योजना केंद्र');
    expect(translatePhrase('Groundnut', 'kn')).toBe('ಕಡಲೆಕಾಯಿ');
    expect(translatePhrase('Community pest sightings require verification by agricultural experts and are tagged accordingly.', 'mr'))
      .toBe('समुदायाने नोंदवलेल्या कीड निरीक्षणांची कृषी तज्ज्ञांकडून पडताळणी आवश्यक आहे आणि त्यानुसार त्यांना चिन्हांकित केले जाते.');
  });

  it.each(['hi', 'kn', 'mr'] as const)('has a translation for every collected static UI phrase in %s', (language) => {
    const missing = [...STATIC_ENGLISH_PHRASES].filter((phrase) => translatePhrase(phrase, language).startsWith(`[Missing ${language}:`));
    expect(missing).toEqual([]);
  });
});
