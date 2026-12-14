# -*- coding: utf-8 -*-
"""Create / rename duplicate-name guards (no SQL unique — existing data kept)."""
from odoo import _, api, models
from odoo.exceptions import ValidationError


class ShahtajNameUniqueMixin(models.AbstractModel):
    _name = 'shahtaj.name.unique.mixin'
    _description = 'Shahtaj Duplicate Name Guard'

    @api.model
    def _shahtaj_skip_duplicate_name_check(self):
        """Skip during module install / explicit bypass — never block upgrades."""
        return bool(
            self.env.context.get('install_mode')
            or self.env.context.get('shahtaj_skip_name_unique')
        )

    @api.model
    def _shahtaj_norm_entity_name(self, name):
        return (name or '').strip()

    @api.model
    def _shahtaj_assert_entity_name_available(
        self,
        *,
        model_name,
        name,
        entity_label,
        extra_domain=None,
        exclude_ids=None,
        active_only=True,
    ):
        """Raise if an active (or any) record already uses this name (CI exact).

        Does not run a DB unique constraint — existing duplicate names remain
        until someone creates or renames into a clash.
        """
        if self._shahtaj_skip_duplicate_name_check():
            return
        norm = self._shahtaj_norm_entity_name(name)
        if not norm:
            return
        Model = self.env[model_name].sudo()
        domain = list(extra_domain or [])
        if active_only and 'active' in Model._fields:
            domain.append(('active', '=', True))
        if exclude_ids:
            domain.append(('id', 'not in', [i for i in exclude_ids if i]))
        # =ilike without wildcards ≈ case-insensitive equality; filter exact
        # after search so names containing %/_ cannot false-match.
        domain.append(('name', '=ilike', norm))
        candidates = Model.with_context(active_test=active_only).search(domain, limit=20)
        clash = candidates.filtered(
            lambda r: self._shahtaj_norm_entity_name(r.name).lower() == norm.lower()
        )[:1]
        if clash:
            raise ValidationError(_(
                '%(entity)s name "%(name)s" is already used. '
                'Choose a different name.',
                entity=entity_label,
                name=norm,
            ))
