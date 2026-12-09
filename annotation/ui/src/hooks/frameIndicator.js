import { useQuasar } from 'quasar'
import { computed } from 'vue'

import utils from '~/libs/utils.js'
import { useAnnotationStore } from '~/store/annotation.js'
import { usePreferenceStore } from '~/store/preference.js'
import { useMainStore } from '~/store/index.js'

export const frameIndicator = () => {
  const ALWAYS_SHOW = true // TODO: load from preferenceStore

  const HEIGHT_UNIT = 16
  const HEIGHT_MARKER = 8

  const COLOR_BACKGROUND = 'linear-gradient(rgba(0, 0, 0, 0.2), rgba(0, 0, 0, 0.2))'
  const COLOR_BACKGROUND_DARK = 'linear-gradient(rgba(255, 255, 255, 0.2), rgba(255, 255, 255, 0.2))'
  const COLOR_KEYFRAME = 'linear-gradient(#000, #000)'
  const COLOR_OBJECT = 'linear-gradient(var(--q-primary), var(--q-primary))'
  const COLOR_REGION = 'linear-gradient(var(--q-info), var(--q-info))'
  const COLOR_SKELETON = 'linear-gradient(var(--q-positive), var(--q-positive))'
  const COLOR_VIDEO_SEGMENT = 'linear-gradient(#2979FF, #2979FF)'

  const annotationStore = useAnnotationStore()
  const preferenceStore = usePreferenceStore()
  const mainStore = useMainStore()
  const q = useQuasar()

  let bgImageList = []
  let bgPositionList = []
  let bgSizeList = []

  const getBackgroundStyleList = (positionHeightOffset = 0) => {
    bgImageList.push(q.dark.isActive ? COLOR_BACKGROUND_DARK : COLOR_BACKGROUND)
    bgPositionList.push(`0% ${12 + positionHeightOffset}px`)
    bgSizeList.push(`100% ${HEIGHT_MARKER}px`)
  }

  const getStyleList = (frameList, colorList, positionHeightOffset = 0) => {
    if (!annotationStore.video.frames) return
    const markerWidthUnit = 100 / (annotationStore.video.frames - 1)
    for (let i = 0; i < frameList.length; i++) {
      const [frame, width] = frameList[i]
      const markerWidth = width * markerWidthUnit
      bgImageList.push(colorList[i])
      bgPositionList.push(
        `${(10000 * frame) / (annotationStore.video.frames - 1) / (100 - markerWidth) - 0.5 * markerWidthUnit}% ${
          12 + positionHeightOffset
        }px`
      )
      bgSizeList.push(`${markerWidth}% ${HEIGHT_MARKER}px`)
    }
  }

  const rangeStyle = computed(() => {
    bgImageList = []
    bgPositionList = []
    bgSizeList = []

    let positionHeightOffset = 0

    // Line 1: Keyframes (always show)
    getStyleList(
      annotationStore.keyframeList.map((keyframe) => [keyframe, 1]),
      annotationStore.keyframeList.map(() => COLOR_KEYFRAME),
      positionHeightOffset
    )

    // Line 2: Objects (only if preference is enabled)
    if (preferenceStore.objects) {
      const frameList = Object.entries(annotationStore.objectAnnotationListMap)
        .filter(([, annotationList]) => annotationList.length)
        .map(([frame]) => [parseInt(frame), 1])
      if (ALWAYS_SHOW || frameList.length) {
      positionHeightOffset += HEIGHT_UNIT
      getBackgroundStyleList(positionHeightOffset)
      getStyleList(
        frameList,
        frameList.map(() => COLOR_OBJECT),
        positionHeightOffset
      )
      }
    }

    // Line 3: Regions (only if preference is enabled)
    if (preferenceStore.regions) {
      const frameList = Object.entries(annotationStore.regionAnnotationListMap)
        .filter(([, annotationList]) => annotationList.length)
        .map(([frame]) => [parseInt(frame), 1])
      if (ALWAYS_SHOW || frameList.length) {
      positionHeightOffset += HEIGHT_UNIT
      getBackgroundStyleList(positionHeightOffset)
      getStyleList(
        frameList,
        frameList.map(() => COLOR_REGION),
        positionHeightOffset
      )
      }
    }

    // Line 4: Skeletons (only if preference is enabled)
    if (preferenceStore.skeletons) {
      const frameList = Object.entries(annotationStore.skeletonAnnotationListMap)
        .filter(([, annotationList]) => annotationList.length)
        .map(([frame]) => [parseInt(frame), 1])
      if (ALWAYS_SHOW || frameList.length) {
      positionHeightOffset += HEIGHT_UNIT
      getBackgroundStyleList(positionHeightOffset)
      getStyleList(
        frameList,
        frameList.map(() => COLOR_SKELETON),
        positionHeightOffset
      )
    }
    }

    // Task 1.1 - video segment line (above the last line)
    if (mainStore.selectedTask === 'Task 1.1 moment prediction') {
      const segments = Object.values(mainStore.task11VideoSegments || {})
      const frameList = segments
        .filter(
          (seg) =>
            seg && typeof seg.start === 'number' && typeof seg.end === 'number' && seg.start >= 0 && seg.end >= 0
        )
        .map((seg) => {
          const left = utils.time2index(seg.start)
          const right = utils.time2index(seg.end)
          const width = Math.max(1, right - left)
          return [left, width]
        })
      if (ALWAYS_SHOW || frameList.length) {
        positionHeightOffset += HEIGHT_UNIT
        getBackgroundStyleList(positionHeightOffset)
        getStyleList(
          frameList,
          frameList.map(() => COLOR_VIDEO_SEGMENT),
          positionHeightOffset
        )
      }
    }

    return {
      '--marker-height': `${32 + positionHeightOffset}px`,
      '--marker-bg-image': bgImageList.join(','),
      '--marker-bg-position': bgPositionList.join(','),
      '--marker-bg-size': bgSizeList.join(',')
    }
  })
  return {
    rangeStyle
  }
}