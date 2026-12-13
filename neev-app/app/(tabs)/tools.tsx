import { SafeAreaView } from 'react-native-safe-area-context';
import { ToolsHub } from '@/components/Tools';
import { Theme } from '@/constants/Theme';

export default function ToolsTab() {
  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: Theme.paper }} edges={['top']}>
      <ToolsHub />
    </SafeAreaView>
  );
}
