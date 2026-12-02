/**
 * Tipografia SysMach (GUIA-DE-ESTILO.md §2.6): Poppins 300–700.
 *
 * - Web: as fontes do pacote são registadas com @font-face numa única família
 *   "Poppins" com pesos reais, por isso `fontWeight` funciona em todo o lado.
 *   Ficheiros servidos pela própria aplicação (sem CDN externa).
 * - Nativo: cada peso é uma família própria (limitação do iOS/Android);
 *   o tema do Paper usa a família certa por variante.
 */
import {
  Poppins_300Light,
  Poppins_400Regular,
  Poppins_400Regular_Italic,
  Poppins_500Medium,
  Poppins_600SemiBold,
  Poppins_700Bold,
  useFonts,
} from '@expo-google-fonts/poppins';
import { Asset } from 'expo-asset';
import { useEffect, useState } from 'react';
import { Platform } from 'react-native';

const WEB_FACES = [
  { weight: 300, style: 'normal', source: Poppins_300Light },
  { weight: 400, style: 'normal', source: Poppins_400Regular },
  { weight: 400, style: 'italic', source: Poppins_400Regular_Italic },
  { weight: 500, style: 'normal', source: Poppins_500Medium },
  { weight: 600, style: 'normal', source: Poppins_600SemiBold },
  { weight: 700, style: 'normal', source: Poppins_700Bold },
] as const;

export const NATIVE_FAMILY = {
  300: 'Poppins_300Light',
  400: 'Poppins_400Regular',
  500: 'Poppins_500Medium',
  600: 'Poppins_600SemiBold',
  700: 'Poppins_700Bold',
} as const;

/** Família a usar para um peso (na Web é sempre "Poppins"). */
export function fontFamily(weight: keyof typeof NATIVE_FAMILY = 400): string {
  return Platform.OS === 'web' ? 'Poppins' : NATIVE_FAMILY[weight];
}

function registerWebFaces(): void {
  if (typeof document === 'undefined' || document.getElementById('sysmach-poppins')) return;
  const css = WEB_FACES.map(({ weight, style, source }) => {
    const uri = Asset.fromModule(source).uri;
    return `@font-face{font-family:'Poppins';font-style:${style};font-weight:${weight};font-display:swap;src:url('${uri}') format('truetype');}`;
  }).join('\n');
  const element = document.createElement('style');
  element.id = 'sysmach-poppins';
  // Fonte por omissão de toda a página (inclui campos nativos do browser).
  element.textContent = `${css}\nhtml,body,input,textarea,button{font-family:'Poppins','Segoe UI',sans-serif;}`;
  document.head.appendChild(element);
}

/** Carrega a Poppins. Na Web não bloqueia (font-display: swap). */
export function useAppFonts(): boolean {
  const [nativeLoaded] = useFonts(
    Platform.OS === 'web'
      ? {}
      : {
          Poppins_300Light,
          Poppins_400Regular,
          Poppins_500Medium,
          Poppins_600SemiBold,
          Poppins_700Bold,
        },
  );
  const [webReady, setWebReady] = useState(Platform.OS !== 'web');
  useEffect(() => {
    if (Platform.OS !== 'web') return;
    registerWebFaces();
    setWebReady(true);
  }, []);
  return Platform.OS === 'web' ? webReady : nativeLoaded;
}
