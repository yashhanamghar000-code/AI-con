import Ionicons from '@expo/vector-icons/Ionicons';
import React from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { Theme } from '@/constants/Theme';
import { withAccess } from '@/components/RequireAccess';
import { DocumentChecker } from '@/components/Tools';
import { useLanguage, type StringKey } from '@/lib/i18n';
import { useStudent } from '@/lib/StudentContext';

function MobileDocumentsScreen() {
  const { profile, documents, toggleDoc } = useStudent();
  const { t } = useLanguage();
  const mandatory = documents.filter((d) => d.status !== 'notNeeded' && d.status !== 'conditional');
  const ready = mandatory.filter((d) => d.status === 'done').length;

  return (
    <ScrollView style={styles.screen} contentContainerStyle={styles.container}>
      <Text style={styles.sub}>{t('docs.sub', { cat: profile.category })}</Text>
      <View style={styles.summaryCard}>
        <Text style={styles.count}>
          {t('docs.ready', { a: ready, b: mandatory.length })}
        </Text>
      </View>
      {documents.map((d) => {
        const done = d.status === 'done';
        return (
          <Pressable key={d.name} style={styles.row} onPress={() => d.status !== 'notNeeded' && toggleDoc(d.name)}>
            <Ionicons
              name={done ? 'checkmark-circle' : d.status === 'notNeeded' ? 'close-circle-outline' : 'ellipse-outline'}
              size={22}
              color={done ? Theme.iris : Theme.muted}
            />
            <View style={{ flex: 1 }}>
              <Text style={styles.name}>{t(`doc.${d.id}` as StringKey)}</Text>
              <Text style={styles.note}>{t(d.noteKey as StringKey, { cat: profile.category })}</Text>
            </View>
            <Text style={styles.status}>{t(`docs.status.${d.status}` as StringKey)}</Text>
          </Pressable>
        );
      })}
      <DocumentChecker />
    </ScrollView>
  );
}

export default withAccess(MobileDocumentsScreen);

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: Theme.paper },
  container: { padding: 16, gap: 10, paddingBottom: 28 },
  sub: { fontSize: 13, color: Theme.muted },
  summaryCard: { backgroundColor: Theme.white, borderRadius: 16, borderWidth: 1, borderColor: Theme.line, padding: 16 },
  count: { fontSize: 22, fontWeight: '800', color: Theme.ink },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, backgroundColor: Theme.white, borderRadius: 16, borderWidth: 1, borderColor: Theme.line, padding: 14 },
  name: { fontSize: 14, fontWeight: '700', color: Theme.ink },
  note: { fontSize: 12, color: Theme.muted },
  status: { fontSize: 10, fontWeight: '700', color: Theme.iris },
});
