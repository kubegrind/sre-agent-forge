---
name: azure-rbac-review
description: Review Azure role assignments, managed identities and service principals for least privilege, and diagnose Azure authorization failures. Use when the user asks who has access to an Azure scope, wants an Azure RBAC or identity audit, sees AuthorizationFailed or 403 errors from Azure, or is choosing a role for a managed identity or pipeline.
---

# Azure RBAC Review

Least-privilege review of Azure role assignments and diagnosis of access failures.

## When to Use
- Auditing access to a subscription, resource group or resource
- An `AuthorizationFailed` or 403 error from Azure
- Choosing a role for a user, managed identity or service principal

## When Not to Use
- AWS identity, use aws-iam-security-review
- Kubernetes RBAC inside a cluster, use kubernetes-troubleshooting
- Wider posture and Key Vault expiry, use Microsoft's azure-compliance
- Network reachability, use cloud-networking

## Steps

Custom guidance: microsoft/azure-skills had no RBAC audit skill at the locked commit.

1. **Fix the scope.** Management group, subscription, resource group or resource. Assignments inherit downward, so check parents too.

2. **List assignments** with `role_assignment_list` at the scope. For many subscriptions, query `authorizationresources` with `arm_execute_query`:
   ```kusto
   authorizationresources
   | where type == "microsoft.authorization/roleassignments"
   | extend principalId = tostring(properties.principalId), principalType = tostring(properties.principalType), scope = tostring(properties.scope), roleId = tostring(properties.roleDefinitionId)
   | project principalId, principalType, scope, roleId
   ```

3. **Rank findings:**
   - Owner, User Access Administrator or Role Based Access Control Administrator at subscription scope or above
   - Contributor where a service-specific role fits
   - Custom roles with `*` in `actions` or `dataActions`
   - Direct user assignments instead of groups
   - Assignments whose principal no longer exists
   - Permanent privileged access where Privileged Identity Management is available

4. **Check workload identities.** Prefer managed identity or workload identity federation over client secrets. One identity per workload, scoped to the resources it uses. Privileged roles on pipeline identities need justification.

5. **Separate the planes.** Control-plane roles such as Contributor do not grant blob, secret or queue data, and data roles do not grant management.

6. **For an access failure,** compare the denied action and scope in the error with the assignments. Then check deny assignments, conditions, policy (`policy_assignment_list`), locks, the wrong tenant or subscription, and propagation, which can take several minutes.

7. **Propose the narrowest fix.** Name the role, scope and principal type, what it adds, and how to revert it. A human applies it.

## Output Format
Per finding: scope, principal type, role, why it matters, proposed change, evidence. Mark anything you could not read as unverified.

## Reference Material
- [Azure RBAC best practices](https://learn.microsoft.com/azure/role-based-access-control/best-practices), [built-in roles](https://learn.microsoft.com/azure/role-based-access-control/built-in-roles), [troubleshooting](https://learn.microsoft.com/azure/role-based-access-control/troubleshooting)

## Notes
- Microsoft Entra directory roles are separate from Azure RBAC and are not covered by these tools.
- Reading assignments needs `Microsoft.Authorization/roleAssignments/read`, which Reader includes.
- Never assign a role to yourself or the agent's identity to get past a denial.
