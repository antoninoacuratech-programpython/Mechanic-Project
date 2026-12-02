/** Mensagens breves de sucesso/erro (toast), partilhadas por toda a aplicação. */
import { createContext, type ReactNode, useCallback, useContext, useMemo, useState } from 'react';
import { Snackbar } from 'react-native-paper';

import { getErrorMessage } from '@/services/api/errors';
import { colors } from '@/theme/tokens';

interface FeedbackValue {
  notify: (message: string) => void;
  notifyError: (error: unknown) => void;
}

const FeedbackContext = createContext<FeedbackValue | null>(null);

export function FeedbackProvider({ children }: { children: ReactNode }) {
  // O texto mantém-se enquanto a mensagem desaparece (animação); só a visibilidade muda.
  const [message, setMessage] = useState<{ text: string; error: boolean }>({ text: '', error: false });
  const [visible, setVisible] = useState(false);

  const show = useCallback((text: string, error: boolean) => {
    setMessage({ text, error });
    setVisible(true);
  }, []);
  const notify = useCallback((text: string) => show(text, false), [show]);
  const notifyError = useCallback((error: unknown) => show(getErrorMessage(error), true), [show]);
  const value = useMemo(() => ({ notify, notifyError }), [notify, notifyError]);

  return (
    <FeedbackContext.Provider value={value}>
      {children}
      <Snackbar
        visible={visible}
        onDismiss={() => setVisible(false)}
        duration={4000}
        style={message.error ? { backgroundColor: colors.error } : undefined}
        action={{ label: 'Fechar', onPress: () => setVisible(false) }}
      >
        {message.text}
      </Snackbar>
    </FeedbackContext.Provider>
  );
}

export function useFeedback(): FeedbackValue {
  const value = useContext(FeedbackContext);
  if (!value) throw new Error('useFeedback tem de ser usado dentro de <FeedbackProvider>.');
  return value;
}
