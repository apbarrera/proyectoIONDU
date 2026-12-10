import { identificationError } from './identification';

describe('identificationError', () => {
  it('acepta cédulas y RUC válidos', () => {
    expect(identificationError('1710000009')).toBe('');
    expect(identificationError('1710000009001')).toBe('');
    expect(identificationError('1790012345001')).toBe('');
  });

  it('rechaza números mal escritos', () => {
    for (const value of ['', '12345', '1234567890', '9910000009', '1780000009', '1710000009000']) {
      expect(identificationError(value)).not.toBe('');
    }
  });
});
