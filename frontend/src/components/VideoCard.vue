<script setup>
import { computed } from 'vue'
import { Download, ExternalLink, Eye, ImageOff, Trash2 } from 'lucide-vue-next'
import { authUrl } from '../api'
import { formatCompact, formatNumber } from '../format'

const props = defineProps({ video: { type: Object, required: true } })
const emit = defineEmits(['open', 'delete'])

const coverUrl = computed(() => {
  const path = props.video?.files?.cover?.url
  return path ? authUrl(path) : ''
})
const videoUrl = computed(() => {
  const path = props.video?.files?.video?.url
  return path ? authUrl(path) : ''
})
const change = computed(() => {
  const item = props.video || {}
  if (item.suppressed) return { text: '已删除不恢复', cls: 'pill-warning' }
  if (item.change_type === 'new') return { text: '新增', cls: 'pill-success' }
  if (item.change_type === 'dropped') return { text: '移出前十', cls: 'pill-danger' }
  if (item.rank_delta > 0) return { text: `上升 ${item.rank_delta}`, cls: 'pill-success' }
  if (item.rank_delta < 0) return { text: `下降 ${Math.abs(item.rank_delta)}`, cls: 'pill-danger' }
  return { text: '排名持平', cls: 'pill-neutral' }
})
</script>

<template>
  <article class="video-card">
    <div class="cover-wrap">
      <img v-if="coverUrl" :src="coverUrl" :alt="video.title" loading="lazy" />
      <div v-else class="cover-fallback"><div class="row" style="flex-direction:column;gap:6px"><ImageOff :size="28" /><span>暂无封面</span></div></div>
      <div class="rank-badge">{{ video.rank ?? '-' }}</div>
      <span class="pill change-badge" :class="change.cls">{{ change.text }}</span>
    </div>
    <div class="video-body">
      <div class="video-title" :title="video.title">{{ video.title || '未命名素材' }}</div>
      <div class="author-row">
        <span class="author-avatar">{{ (video.author_name || '?').slice(0, 1) }}</span>
        <span class="truncate">{{ video.author_name || '未知账号' }}</span>
        <span class="muted">· 粉丝 {{ formatCompact(video.followers_value) }}</span>
      </div>
      <div class="metrics">
        <span class="metric">跑量分 <strong>{{ video.run_score ?? 0 }}</strong></span>
        <span class="metric">投放 <strong>{{ video.delivery_days || 0 }}天</strong></span>
        <span class="metric" :title="video.delivery_period">{{ video.delivery_period || '周期未知' }}</span>
      </div>
      <div class="metrics">
        <span class="metric">赞 <strong>{{ formatNumber(video.like_count) }}</strong></span>
        <span class="metric">评 <strong>{{ formatNumber(video.comment_count) }}</strong></span>
        <span class="metric">享 <strong>{{ formatNumber(video.share_count) }}</strong></span>
        <span class="pill" :class="video.has_video ? 'pill-success' : 'pill-warning'">{{ video.has_video ? '视频已保存' : '视频未保存' }}</span>
      </div>
      <div class="video-actions">
        <button class="btn btn-sm" @click="emit('open', video)"><Eye :size="14" />详情</button>
        <a v-if="videoUrl" class="btn btn-sm" :href="videoUrl" download><Download :size="14" />下载</a>
        <a v-if="video.source_url" class="btn btn-sm btn-ghost" :href="video.source_url" target="_blank" rel="noreferrer"><ExternalLink :size="14" />抖音</a>
        <button v-if="!video.deleted_at" class="btn btn-sm btn-danger-ghost" @click="emit('delete', video)"><Trash2 :size="14" />删除</button>
      </div>
    </div>
  </article>
</template>
