<script setup>
const props = defineProps({
  files: {
    type: Array,
    default: () => [],
  },
  total: {
    type: Number,
    default: 0,
  },
  isLoading: {
    type: Boolean,
    default: false,
  },
});

const emits = defineEmits(['delete']);

function formatBytes(bytes) {
  if (!Number.isFinite(bytes)) return '-';
  if (bytes === 0) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB', 'TB'];
  const index = Math.floor(Math.log(bytes) / Math.log(1024));
  const value = bytes / 1024 ** index;
  return `${value.toFixed(index === 0 ? 0 : 1)} ${units[index]}`;
}

function formatDate(value) {
  if (!value) return '-';
  return new Intl.DateTimeFormat('ko-KR', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(value));
}
</script>

<template>
  <div class="table-wrapper">
    <header class="table-header">
      <h2>파일 목록</h2>
      <span class="meta">총 {{ total }}건</span>
    </header>

    <table>
      <thead>
        <tr>
          <th>파일명</th>
          <th>설명</th>
          <th>크기</th>
          <th>유형</th>
          <th>업로드 시각</th>
          <th>동작</th>
        </tr>
      </thead>
      <tbody v-if="files.length">
        <tr v-for="file in files" :key="file.id">
          <td class="filename">
            <a :href="file.downloadUrl" target="_blank" rel="noopener">
              {{ file.filename }}
            </a>
          </td>
          <td>{{ file.description || '-' }}</td>
          <td>{{ formatBytes(file.file_size) }}</td>
          <td>{{ file.mime_type || '-' }}</td>
          <td>{{ formatDate(file.upload_time) }}</td>
          <td class="actions">
            <button type="button" @click="emits('delete', file)" class="danger">
              삭제
            </button>
          </td>
        </tr>
      </tbody>
      <tbody v-else>
        <tr>
          <td class="empty" colspan="6">
            {{ isLoading ? '불러오는 중...' : '표시할 파일이 없습니다.' }}
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.table-wrapper {
  margin-top: 2rem;
  background-color: #ffffff;
  border-radius: 12px;
  box-shadow: 0 18px 40px rgba(15, 23, 42, 0.08);
  overflow: hidden;
}

.table-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 1.5rem;
  border-bottom: 1px solid #e2e8f0;
}

.table-header h2 {
  margin: 0;
  font-size: 1.25rem;
  color: #1f2937;
}

.meta {
  color: #64748b;
  font-size: 0.95rem;
}

table {
  width: 100%;
  border-collapse: collapse;
}

th,
td {
  padding: 1rem;
  text-align: left;
  border-bottom: 1px solid #f1f5f9;
}

th {
  background-color: #f8fafc;
  font-weight: 600;
  color: #334155;
}

.filename a {
  color: #2563eb;
  font-weight: 600;
}

.actions {
  display: flex;
  gap: 0.5rem;
}

button.danger {
  padding: 0.5rem 1rem;
  border: none;
  border-radius: 6px;
  background-color: #ef4444;
  color: #fff;
  font-weight: 600;
  transition: background-color 0.2s ease;
}

button.danger:hover {
  background-color: #dc2626;
}

.empty {
  text-align: center;
  padding: 2.5rem;
  color: #94a3b8;
}
</style>

