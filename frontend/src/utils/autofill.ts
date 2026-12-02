/**
 * Preenchimento automático do browser (Web).
 *
 * O Chrome preenche credenciais guardadas sem disparar eventos que o React
 * Native Web receba, e só expõe o valor depois de um gesto do utilizador.
 * No momento do envio (que é um gesto), lê-se o valor real do campo na página
 * para que o que o utilizador vê seja o que é enviado.
 */
import { Platform } from 'react-native';

/** Valor actual do campo com o `nativeID` indicado, ou null fora da Web. */
export function readFieldValue(nativeID: string): string | null {
  if (Platform.OS !== 'web' || typeof document === 'undefined') return null;
  const element = document.getElementById(nativeID);
  return element instanceof HTMLInputElement ? element.value : null;
}
