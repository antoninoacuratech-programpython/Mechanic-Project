import { QueryClientProvider } from '@tanstack/react-query';
import { Slot } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { PaperProvider, Portal } from 'react-native-paper';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { FullScreenLoading } from '@/components/FullScreenLoading';
import { AuthProvider } from '@/contexts/AuthContext';
import { FeedbackProvider } from '@/contexts/FeedbackContext';
import { queryClient } from '@/services/queryClient';
import { useAppFonts } from '@/theme/fonts';
import { AppIcon } from '@/theme/icons';
import { paperTheme } from '@/theme/theme';

/** Raiz: fornecedores globais. A navegação protegida está nos layouts de grupo. */
export default function RootLayout() {
  const fontsReady = useAppFonts();
  return (
    <SafeAreaProvider>
      <PaperProvider
        theme={paperTheme}
        settings={{
          // Font Awesome 6 (GUIA-DE-ESTILO §5), com recurso ao Material.
          icon: ({ name, size, color }) => <AppIcon name={String(name)} size={size} color={color} />,
        }}
      >
        {fontsReady ? (
          <QueryClientProvider client={queryClient}>
            <AuthProvider>
              <FeedbackProvider>
                <StatusBar style="light" />
                {/* Os diálogos (Portal) são desenhados aqui, dentro de todos os
                    fornecedores: consultas, sessão e mensagens funcionam neles. */}
                <Portal.Host>
                  <Slot />
                </Portal.Host>
              </FeedbackProvider>
            </AuthProvider>
          </QueryClientProvider>
        ) : (
          <FullScreenLoading />
        )}
      </PaperProvider>
    </SafeAreaProvider>
  );
}
