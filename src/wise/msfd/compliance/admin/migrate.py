# pylint: skip-file
""" admin.py """
# coding=utf-8
from __future__ import absolute_import
from __future__ import print_function
import logging
import transaction

from zope.interface import alsoProvides

from plone import api
from plone.api import portal

from plone.protect.interfaces import IDisableCSRFProtection
from Products.CMFCore.utils import getToolByName
from Products.Five.browser import BrowserView
from Products.PluggableAuthService.interfaces.plugins import IUserEnumerationPlugin

from wise.msfd.translation import Translation
from wise.msfd.translation.interfaces import ITranslationsStorage


from plone.base.interfaces import IPloneSiteRoot
from plone.dexterity.interfaces import IDexterityContent


logger = logging.getLogger('wise.msfd')


class MigrateTranslationStorage(BrowserView):
    """MigrateTranslationStorage"""

    def __call__(self):
        site = portal.get()
        storage = ITranslationsStorage(site)
        count = 0

        for langstore in storage.values():
            for original, translated in langstore.items():
                count = +1

                if hasattr(translated, 'text'):
                    translated = translated.text
                translated = Translation(translated, 'original')

                if not translated.text.startswith('?'):
                    translated.approved = True

                langstore[original] = translated

        return "Migrated {} strings".format(count)


class MigrateEionetGroups(BrowserView):
    """Migrate local roles from extranet- groups to local- groups"""

    def _migrate_principal(self, obj, new_principal, final_roles,
                           portal_groups, seen_groups):
        """Set the local roles of a migrated principal"""

        if new_principal not in seen_groups:
            if not portal_groups.getGroupById(new_principal):
                portal_groups.addGroup(new_principal)
            seen_groups.add(new_principal)

        obj.manage_setLocalRoles(new_principal, final_roles)

    def migrate_local_roles(self, obj, principal_counts, portal_groups,
                            seen_groups, dry_run=True):
        changed = False
        local_roles = obj.get_local_roles()

        for principal, roles in local_roles:
            if not principal.startswith("extranet-"):
                continue

            principal_counts[principal] = principal_counts.get(
                principal, 0) + 1

            new_principal = principal.replace("extranet-", "local-")
            existing_roles = dict(local_roles).get(new_principal, [])
            if set(roles).issubset(set(existing_roles)):
                continue

            final_roles = list(set(roles) | set(existing_roles))
            logger.info(
                "Migrating %s -> %s on %s",
                principal, new_principal, obj.absolute_url(1)
            )

            if dry_run:
                continue

            self._migrate_principal(
                obj, new_principal, final_roles, portal_groups, seen_groups)
            changed = True

        return changed

    def _object_path(self, obj, current_rel_path):
        """Return the relative path of an object"""

        try:
            return obj.absolute_url(1)
        except Exception:
            return current_rel_path

    def _child_id(self, child):
        """Return the id of a child object, or None on errors"""

        try:
            return child.getId()
        except Exception:
            return None

    def _child_rel_path(self, current_rel_path, child_id):
        """Return the relative path of a child object"""

        if current_rel_path:
            return "{}/{}".format(current_rel_path, child_id)

        return child_id

    def _push_children(self, obj, stack, current_rel_path, path):
        """Push the eligible children of an object onto the stack"""

        if not hasattr(obj, "objectValues"):
            return

        try:
            children = obj.objectValues()
        except Exception:
            logger.exception("Error getting children for %s", path)
            return

        for child in children:
            child_id = self._child_id(child)

            if not child_id:
                continue

            if not (
                IDexterityContent.providedBy(child)
                or IPloneSiteRoot.providedBy(child)
            ):
                continue

            stack.append(
                (child, self._child_rel_path(current_rel_path, child_id)))

    def _summary(self, dry_run, total_objects, principal_counts):
        """Return the summary report of the migration"""

        lines = [
            "Migration finished.",
            "Total objects processed: {}".format(total_objects),
            "",
        ]

        for name in sorted(principal_counts):
            lines.append(
                "{}: {} objects".format(name, principal_counts[name])
            )

        lines.append("")
        lines.append(
            "Dry run - no changes committed."
            if dry_run else "Changes committed."
        )

        return "\n".join(lines)

    def __call__(self):
        alsoProvides(self.request, IDisableCSRFProtection)
        dry_run = not self.request.get("run")
        portal = api.portal.get()
        portal_groups = getToolByName(portal, "portal_groups")

        stack = [(portal, "")]
        seen_paths = set()
        total_objects = 0
        principal_counts = {}
        seen_groups = set()

        while stack:
            obj, current_rel_path = stack.pop()
            path = self._object_path(obj, current_rel_path)

            if path in seen_paths:
                continue
            seen_paths.add(path)
            total_objects += 1

            try:
                self.migrate_local_roles(
                    obj, principal_counts, portal_groups,
                    seen_groups, dry_run=dry_run
                )
            except Exception:
                logger.exception("Error processing %s", path)

            if not dry_run and total_objects % 1000 == 0:
                transaction.commit()
                logger.info("Committed batch at %d objects", total_objects)

            self._push_children(obj, stack, current_rel_path, path)

        if not dry_run:
            transaction.commit()

        return self._summary(dry_run, total_objects, principal_counts)


class MigrateEionetUsers(BrowserView):
    """Migrate eionet users from extranet- groups to local- groups"""

    def get_new_userid(self, acl_users, email):
        new_userid = acl_users.searchUsers(login=email)
        new_userid = [u['id'] for u in new_userid if u['login'] == email]

        return new_userid

    def _add_user_to_group(self, portal_groups, new_userid, target_group,
                           dry_run):
        """Add a user to the target group, return 1 if it was added"""

        target_members = portal_groups.getGroupMembers(target_group)

        if target_members and new_userid in target_members:
            logger.info(
                "User %s already in target group %s",
                new_userid, target_group)

            return 0

        if dry_run:
            logger.info(
                "[DRY RUN] Would add %s to group %s",
                new_userid, target_group)

            return 0

        api.group.add_user(groupname=target_group, username=new_userid)
        logger.info(
            "Added %s to group %s", new_userid, target_group)

        return 1

    def _match_member(self, acl_users, portal_groups, email, group_id,
                      target_group, dry_run):
        """Match a member by email to a new user.

        Returns (new_userid, migrated, ambiguous).
        """

        new_userids = self.get_new_userid(acl_users, email)

        if len(new_userids) != 1:
            logger.warning(
                "Expected 1 new user for email %s, found %d",
                email, len(new_userids))
            ambiguous = {
                "email": email,
                "extranet_group": group_id,
                "new_users_count": len(new_userids),
            }

            return "?", 0, ambiguous

        new_userid = new_userids[0]
        migrated = self._add_user_to_group(
            portal_groups, new_userid, target_group, dry_run)

        return new_userid, migrated, None

    def _member_row(self, group_id, member, portal_groups, acl_users,
                    dry_run):
        """Return the (row, migrated, ambiguous) of one group member"""

        userid = member.getId()
        logger.info("Processing member %s in group %s", userid, group_id)
        fullname = member.getProperty("fullname", "") or "-"
        email = member.getProperty("email", "") or "-"
        new_userid = "-"
        target_group = group_id.replace("extranet-", "local-", 1)
        migrated = 0
        ambiguous = None

        if email != "-":
            new_userid, migrated, ambiguous = self._match_member(
                acl_users, portal_groups, email, group_id, target_group,
                dry_run)

        row = {
            "group": group_id,
            "userid": userid,
            "fullname": fullname,
            "email": email,
            "new_userid": new_userid,
        }

        return row, migrated, ambiguous

    def _migrate_group(self, group, portal_groups, acl_users, dry_run):
        """Return the (rows, migrated, ambiguous) of one group"""

        rows = []
        ambiguous_emails = []
        migrated = 0
        group_id = group['id']

        if not group_id.startswith("extranet-wisemarine-msfd"):
            return rows, migrated, ambiguous_emails

        logger.info("Getting members for group %s", group_id)
        group_obj = portal_groups.getGroupById(group_id)

        if group_obj is None:
            logger.warning("Group %s not found in portal_groups", group_id)

            return rows, migrated, ambiguous_emails

        members = group_obj.getGroupMembers()

        if not members:
            logger.info("Group %s has no members", group_id)
            rows.append({
                "group": group_id,
                "userid": "-",
                "fullname": "-",
                "email": "-",
                "new_userid": "-",
            })

        for member in members:
            row, member_migrated, ambiguous = self._member_row(
                group_id, member, portal_groups, acl_users, dry_run)
            rows.append(row)
            migrated += member_migrated

            if ambiguous:
                ambiguous_emails.append(ambiguous)

        return rows, migrated, ambiguous_emails

    def __call__(self):
        alsoProvides(self.request, IDisableCSRFProtection)
        dry_run = not self.request.get("run")
        portal = api.portal.get()
        portal_groups = getToolByName(portal, "portal_groups")
        acl_users = getToolByName(portal, "acl_users")
        rows = []
        ambiguous_emails = []
        migrated = 0

        for group in portal_groups.searchGroups():
            group_rows, group_migrated, group_ambiguous = \
                self._migrate_group(group, portal_groups, acl_users, dry_run)
            rows.extend(group_rows)
            migrated += group_migrated
            ambiguous_emails.extend(group_ambiguous)

        if not dry_run:
            transaction.commit()

        rows.sort(key=lambda r: (r["group"], r["userid"]))
        logger.info("Total entries: %d", len(rows))
        self.rows = rows
        self.dry_run = dry_run
        self.migrated = migrated
        self.ambiguous_emails = ambiguous_emails
        return self.index()
