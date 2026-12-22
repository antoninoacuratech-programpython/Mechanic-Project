/**
 * IconButton do Paper (mesma API) que mostra o nome da acção ao pousar o rato.
 * O texto é o `accessibilityLabel`, por isso é sempre o que o leitor de ecrã lê.
 *
 * Não usa o Tooltip do Paper: na Web esse envolve o botão noutro Pressable e
 * cria uma segunda paragem do Tab em cada ícone.
 */
import { type ComponentProps, useState } from 'react';
import { Platform, StyleSheet, useWindowDimensions, View } from 'react-native';
import { IconButton as PaperIconButton, Portal, Text } from 'react-native-paper';

import { colors, radius, shadows, spacing } from '@/theme/tokens';

type Props = ComponentProps<typeof PaperIconButton> & { accessibilityLabel: string };

interface Anchor {
  left: number;
  right: number;
  top: number;
  bottom: number;
}

/** Espaço reservado por baixo do botão; sem ele, o nome aparece por cima. */
const LABEL_SPACE = 44;

export function IconButton({ accessibilityLabel, onPress, ...rest }: Props) {
  const window = useWindowDimensions();
  const [anchor, setAnchor] = useState<Anchor | null>(null);

  // Só a Web tem rato; no telemóvel não há "pousar".
  const hover =
    Platform.OS === 'web'
      ? {
          onHoverIn: (event: { currentTarget: unknown }) => {
            const { left, right, top, bottom } = (event.currentTarget as HTMLElement).getBoundingClientRect();
            setAnchor({ left, right, top, bottom });
          },
          onHoverOut: () => setAnchor(null),
        }
      : undefined;

  return (
    <>
      <PaperIconButton
        {...rest}
        {...hover}
        accessibilityLabel={accessibilityLabel}
        onPress={
          onPress
            ? (event) => {
                setAnchor(null);
                return onPress(event);
              }
            : undefined
        }
      />
      {anchor ? (
        <Portal>
          <View
            aria-hidden
            style={[
              styles.label,
              // Abre para o lado com mais espaço, para nunca sair do ecrã.
              anchor.left > window.width / 2 ? { right: window.width - anchor.right } : { left: anchor.left },
              anchor.bottom + LABEL_SPACE > window.height
                ? { bottom: window.height - anchor.top + spacing.xs }
                : { top: anchor.bottom + spacing.xs },
            ]}
          >
            <Text style={styles.text}>{accessibilityLabel}</Text>
          </View>
        </Portal>
      ) : null}
    </>
  );
}

const styles = StyleSheet.create({
  label: {
    position: 'absolute',
    maxWidth: 320,
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: radius.sm,
    backgroundColor: colors.navy900,
    pointerEvents: 'none',
    ...shadows.pop,
  },
  text: { color: colors.white, fontSize: 12 },
});
