<script setup>
import {
  computed,
  onBeforeUnmount,
  onMounted,
  reactive,
  ref,
} from 'vue';
import {
  onAuthStateChanged,
  signInWithPopup,
  signOut,
} from 'firebase/auth';
import FileUploadForm from './components/FileUploadForm.vue';
import FileTable from './components/FileTable.vue';
import {
  deleteFile,
  fetchFiles,
  getDownloadUrl,
  setAuthToken,
  uploadFile,
} from './services/api.js';
import { auth, googleProvider } from './firebase/app.js';

const state = reactive({
  files: [],
  total: 0,
  skip: 0,
  limit: 20,
});

const isLoading = ref(false);
const isUploading = ref(false);
const uploadProgress = ref(0);
const globalError = ref('');
const user = ref(null);
const authToken = ref(null);

const hasMore = computed(() => state.files.length < state.total);
const isAuthenticated = computed(
  () => Boolean(user.value && authToken.value),
);

let unsubscribeAuth = null;
let progressResetTimer = null;

function resetFiles() {
  state.files = [];
  state.total = 0;
  state.skip = 0;
}

async function ensureAuthToken(force = false) {
  const currentUser = auth.currentUser;
  if (!currentUser) {
    authToken.value = null;
    setAuthToken(null);
    return null;
  }

  try {
    const token = await currentUser.getIdToken(force);
    authToken.value = token;
    setAuthToken(token);
    return token;
  } catch (error) {
    console.error('[auth] 토큰 갱신 실패:', error);
    authToken.value = null;
    setAuthToken(null);
    globalError.value =
      'Firebase 토큰 갱신에 실패했습니다. 다시 로그인해 주세요.';
    return null;
  }
}

async function withAuthRetry(action) {
  const token = await ensureAuthToken();
  if (!token) {
    return null;
  }

  try {
    return await action();
  } catch (error) {
    if (error?.response?.status === 401) {
      const refreshed = await ensureAuthToken(true);
      if (refreshed) {
        return action();
      }
    }
    throw error;
  }
}

async function loadFiles({ append = false } = {}) {
  if (!auth.currentUser) {
    resetFiles();
    return;
  }

  isLoading.value = true;
  globalError.value = '';

  try {
    const data = await withAuthRetry(() =>
      fetchFiles({ skip: state.skip, limit: state.limit }),
    );
    if (!data) {
      return;
    }

    const filesWithLinks = data.files.map((file) => ({
      ...file,
      downloadUrl: getDownloadUrl(file.id),
    }));

    if (append) {
      state.files = [...state.files, ...filesWithLinks];
    } else {
      state.files = filesWithLinks;
    }
    state.total = data.total;
  } catch (error) {
    globalError.value =
      error?.response?.data?.detail ??
      error?.message ??
      '파일 목록을 불러오는 중 문제가 발생했습니다.';
  } finally {
    isLoading.value = false;
  }
}

async function handleUpload(payload) {
  if (progressResetTimer) {
    clearTimeout(progressResetTimer);
    progressResetTimer = null;
  }
  uploadProgress.value = 0;
  isUploading.value = true;
  globalError.value = '';
  try {
    await withAuthRetry(() =>
      uploadFile(payload, {
        onUploadProgress: (percent) => {
          if (typeof percent === 'number' && !Number.isNaN(percent)) {
            uploadProgress.value = percent;
          }
        },
      }),
    );
    uploadProgress.value = 100;
    state.skip = 0;
    await loadFiles();
  } catch (error) {
    uploadProgress.value = 0;
    throw new Error(
      error?.response?.data?.detail ??
        error?.message ??
        '파일 업로드에 실패했습니다.',
    );
  } finally {
    isUploading.value = false;
    progressResetTimer = setTimeout(() => {
      uploadProgress.value = 0;
      progressResetTimer = null;
    }, 700);
  }
}

async function handleDelete(file) {
  if (!window.confirm(`'${file.filename}' 파일을 삭제하시겠습니까?`)) {
    return;
  }
  globalError.value = '';
  try {
    await withAuthRetry(() => deleteFile(file.id));
    state.skip = 0;
    await loadFiles();
  } catch (error) {
    globalError.value =
      error?.response?.data?.detail ??
      error?.message ??
      '파일 삭제에 실패했습니다.';
  }
}

async function handleLoadMore() {
  state.skip += state.limit;
  await loadFiles({ append: true });
}

async function handleSignIn() {
  globalError.value = '';
  try {
    await signInWithPopup(auth, googleProvider);
  } catch (error) {
    console.error('[auth] 로그인 실패:', error);
    globalError.value =
      error?.message ?? 'Firebase 로그인에 실패했습니다. 다시 시도해 주세요.';
  }
}

async function handleSignOut() {
  globalError.value = '';
  try {
    await signOut(auth);
    authToken.value = null;
    setAuthToken(null);
    resetFiles();
    uploadProgress.value = 0;
  } catch (error) {
    console.error('[auth] 로그아웃 실패:', error);
    globalError.value =
      error?.message ?? '로그아웃에 실패했습니다. 잠시 후 다시 시도해 주세요.';
  }
}

onMounted(() => {
  unsubscribeAuth = onAuthStateChanged(auth, async (currentUser) => {
    user.value = currentUser;
    if (currentUser) {
      await ensureAuthToken();
      state.skip = 0;
      await loadFiles();
    } else {
      authToken.value = null;
      setAuthToken(null);
      resetFiles();
    }
  });
});

onBeforeUnmount(() => {
  if (unsubscribeAuth) {
    unsubscribeAuth();
  }
  if (progressResetTimer) {
    clearTimeout(progressResetTimer);
  }
});
</script>

<template>
  <div class="layout">
    <header class="hero">
      <h1>파일 서버 관리</h1>
      <p>Firebase 인증과 FastAPI 백엔드에 연결된 파일 관리 대시보드입니다.</p>
    </header>

    <section class="auth-bar">
      <div v-if="isAuthenticated" class="profile">
        <img
          v-if="user?.photoURL"
          :src="user.photoURL"
          alt="프로필"
          class="avatar"
        />
        <div class="info">
          <strong>{{ user?.displayName || user?.email }}</strong>
          <span>{{ user?.email }}</span>
        </div>
        <button type="button" class="secondary" @click="handleSignOut">
          로그아웃
        </button>
      </div>
      <div v-else class="signin">
        <p>파일 업로드·삭제 기능을 사용하려면 Firebase 로그인 후 이용하세요.</p>
        <button type="button" class="primary" @click="handleSignIn">
          Google 계정으로 로그인
        </button>
      </div>
    </section>

    <main>
      <FileUploadForm
        v-if="isAuthenticated"
        :on-upload="handleUpload"
        :is-uploading="isUploading"
        :progress="uploadProgress"
      />

      <p v-if="globalError" class="global-error">
        {{ globalError }}
      </p>

      <FileTable
        :files="state.files"
        :total="state.total"
        :is-loading="isLoading"
        @delete="handleDelete"
      />

      <div v-if="isAuthenticated && hasMore" class="load-more">
        <button type="button" :disabled="isLoading" @click="handleLoadMore">
          {{ isLoading ? '불러오는 중...' : '더 보기' }}
        </button>
      </div>
    </main>
  </div>
</template>

<style scoped>
.layout {
  max-width: 960px;
  margin: 0 auto;
  padding: 2.5rem 1.5rem 3rem;
}

.hero {
  text-align: center;
  margin-bottom: 2rem;
}

.hero h1 {
  margin: 0;
  font-size: 2.5rem;
  font-weight: 800;
  color: #1e293b;
}

.hero p {
  margin-top: 0.75rem;
  color: #64748b;
  font-size: 1.1rem;
}

.auth-bar {
  margin-bottom: 1.5rem;
  padding: 1.5rem;
  border-radius: 12px;
  background-color: #ffffff;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1.5rem;
  box-shadow: 0 14px 30px rgba(15, 23, 42, 0.08);
  flex-wrap: wrap;
}

.profile {
  display: flex;
  align-items: center;
  gap: 1rem;
  width: 100%;
}

.signin {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  gap: 1rem;
  flex-wrap: wrap;
}

.signin p {
  margin: 0;
  flex: 1;
  color: #475569;
}

.avatar {
  width: 48px;
  height: 48px;
  border-radius: 50%;
  object-fit: cover;
}

.info {
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
}

.info strong {
  color: #1f2937;
}

.info span {
  color: #64748b;
  font-size: 0.9rem;
}

.primary,
.secondary {
  border: none;
  border-radius: 999px;
  padding: 0.75rem 1.75rem;
  font-weight: 600;
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.primary {
  background: linear-gradient(135deg, #6366f1, #2563eb);
  color: #fff;
}

.primary:hover {
  transform: translateY(-1px);
  box-shadow: 0 12px 22px rgba(79, 70, 229, 0.35);
}

.secondary {
  background-color: #e2e8f0;
  color: #334155;
}

.secondary:hover {
  transform: translateY(-1px);
  box-shadow: 0 10px 20px rgba(148, 163, 184, 0.35);
}

main {
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
}

.global-error {
  margin: 0;
  padding: 1rem;
  border-radius: 10px;
  background-color: #fee2e2;
  color: #b91c1c;
  font-weight: 600;
}

.load-more {
  display: flex;
  justify-content: center;
  padding-bottom: 2rem;
}

.load-more button {
  padding: 0.75rem 1.75rem;
  border: none;
  border-radius: 999px;
  background: linear-gradient(135deg, #34d399, #10b981);
  color: #fff;
  font-weight: 700;
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.load-more button:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 10px 20px rgba(16, 185, 129, 0.35);
}

.load-more button:disabled {
  cursor: not-allowed;
  filter: grayscale(0.4);
}

@media (max-width: 640px) {
  .auth-bar {
    align-items: flex-start;
  }

  .profile,
  .signin {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>

