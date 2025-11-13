<script setup>
import { ref } from 'vue';

const props = defineProps({
  onUpload: {
    type: Function,
    required: true,
  },
  isUploading: {
    type: Boolean,
    default: false,
  },
  progress: {
    type: Number,
    default: 0,
  },
});

const fileInput = ref(null);
const description = ref('');
const errorMessage = ref('');

async function handleSubmit(event) {
  event.preventDefault();
  errorMessage.value = '';

  const file = fileInput.value?.files?.[0];
  if (!file) {
    errorMessage.value = '업로드할 파일을 선택하세요.';
    return;
  }

  try {
    await props.onUpload({
      file,
      description: description.value.trim() || undefined,
    });
    description.value = '';
    if (fileInput.value) {
      fileInput.value.value = '';
    }
  } catch (error) {
    errorMessage.value = error?.message ?? '업로드에 실패했습니다.';
  }
}
</script>

<template>
  <form class="upload-form" @submit="handleSubmit">
    <div class="field">
      <label for="file">파일 선택</label>
      <input
        id="file"
        ref="fileInput"
        type="file"
        :disabled="props.isUploading"
        required
      />
    </div>

    <div class="field">
      <label for="description">설명 (선택)</label>
      <input
        id="description"
        v-model="description"
        type="text"
        :disabled="props.isUploading"
        placeholder="파일 설명을 입력하세요."
      />
    </div>

    <div class="actions">
      <button type="submit" :disabled="props.isUploading">
        {{ props.isUploading ? '업로드 중...' : '업로드' }}
      </button>
    </div>

    <div v-if="props.isUploading" class="progress">
      <div class="bar">
        <div
          class="fill"
          :style="{ width: `${Math.max(0, Math.min(props.progress ?? 0, 100))}%` }"
        ></div>
      </div>
      <span class="percent">
        {{
          props.progress === null || Number.isNaN(props.progress)
            ? '전송 중...'
            : `${Math.round(props.progress)}%`
        }}
      </span>
    </div>

    <p v-if="errorMessage" class="error">
      {{ errorMessage }}
    </p>
  </form>
</template>

<style scoped>
.upload-form {
  display: grid;
  gap: 1rem;
  padding: 1.5rem;
  background-color: #ffffff;
  border-radius: 12px;
  box-shadow: 0 10px 30px rgba(15, 23, 42, 0.08);
}

.field {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

label {
  font-weight: 600;
  color: #334155;
}

input[type='file'] {
  padding: 0.5rem;
  border: 1px solid #cbd5f5;
  border-radius: 8px;
}

input[type='text'] {
  padding: 0.75rem;
  border-radius: 8px;
  border: 1px solid #cbd5f5;
  transition: border-color 0.2s ease;
}

input[type='text']:focus {
  outline: none;
  border-color: #2563eb;
}

.actions {
  display: flex;
  justify-content: flex-end;
}

button {
  padding: 0.75rem 1.5rem;
  border: none;
  border-radius: 8px;
  background: linear-gradient(135deg, #6366f1, #2563eb);
  color: #fff;
  font-weight: 600;
  transition: filter 0.2s ease;
}

button:disabled {
  cursor: not-allowed;
  filter: grayscale(0.4);
}

.progress {
  display: grid;
  gap: 0.4rem;
}

.bar {
  position: relative;
  width: 100%;
  height: 0.75rem;
  border-radius: 999px;
  background-color: #e2e8f0;
  overflow: hidden;
}

.fill {
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(135deg, #60a5fa, #2563eb);
  transition: width 0.2s ease-out;
}

.percent {
  font-size: 0.85rem;
  color: #475569;
  font-weight: 600;
}

.error {
  color: #dc2626;
  font-size: 0.9rem;
}
</style>

