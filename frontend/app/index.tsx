import { Redirect } from 'expo-router';

import { FullScreenLoading } from '@/components/FullScreenLoading';
import { useAuth } from '@/contexts/AuthContext';
import { homeFor } from '@/navigation/destination';

/** Ponto de entrada: encaminha conforme a sessão. */
export default function Index() {
  const { status, session } = useAuth();
  const destination = homeFor(status, session);
  return destination ? <Redirect href={destination} /> : <FullScreenLoading />;
}
