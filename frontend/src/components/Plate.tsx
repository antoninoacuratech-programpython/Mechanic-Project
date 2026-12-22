import { StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { fontFamily } from '@/theme/fonts';
import { colors } from '@/theme/tokens';

/** Matrícula: sempre neste componente, nunca texto solto. */
export function Plate({ plate }: { plate: string }) {
  return (
    <View style={styles.plate} accessibilityLabel={`Matrícula ${plate}`}>
      <Text style={styles.text} numberOfLines={1}>
        {plate}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  plate: {
    alignSelf: 'flex-start',
    borderWidth: 1,
    borderColor: colors.borderStrong,
    borderRadius: 6,
    paddingHorizontal: 8,
    paddingVertical: 2,
    backgroundColor: colors.gray100,
  },
  text: {
    fontSize: 12,
    lineHeight: 16,
    letterSpacing: 0.7,
    color: colors.navy900,
    fontFamily: fontFamily(600),
    fontWeight: '600',
  },
});
