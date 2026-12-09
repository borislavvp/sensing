// Both download buttons must produce the same ranking data.
export function buildRecommendationExport(scenes, acceptedRecommendations) {
  return scenes.map((scene, sceneIndex) => {
    const sceneAccepted = acceptedRecommendations.filter(rec => rec.scene_index === sceneIndex)
    const acceptedItems = sceneAccepted.map((accepted, index) => {
      const source = scene.actions?.find(action => action.id === accepted.original_id)
      // Fall back to the source for entries created before original_action was recorded.
      const originalContent = accepted.original_action ?? source?.action ?? accepted.action
      return {
        type: accepted.type.toLowerCase(),
        original_content: originalContent,
        modified_content: accepted.action !== originalContent ? accepted.action : '',
        time_interval: accepted.time_interval?.length === 2 ? accepted.time_interval : [-1, -1],
        id: accepted.original_id ?? '',
        number: index + 1,
        object_list: accepted.object_list && Object.keys(accepted.object_list).length > 0
          ? accepted.object_list : []
      }
    })
    // Preserve the complete original candidate pool, regardless of acceptance
    // or edits. Accepted results reference these candidates by ID separately.
    return {
      start_time: scene.start_time,
      end_time: scene.end_time,
      recommendation_list: (scene.actions || [])
        .map(action => ({ id: action.id, type: action.type.toLowerCase(), content: action.action })),
      accepted_recommendation_list: acceptedItems
    }
  })
}
