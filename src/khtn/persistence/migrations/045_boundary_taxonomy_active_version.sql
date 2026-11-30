-- At most one taxonomy version can be selected for new authoring at a time.
CREATE UNIQUE INDEX curriculum_concept_one_active_version
 ON curriculum_concept_versions(tenant_id,concept_id) WHERE status='ACTIVE';
