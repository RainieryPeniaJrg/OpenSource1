/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Features.Users.Dtos;

namespace OpenSource1.Application.Features.Users;

public interface IUserAdminService
{
    Task<IReadOnlyList<UserSummaryResponse>> ListUsersAsync(
        string? search = null, string? role = null, bool? isActive = null, CancellationToken cancellationToken = default);
    Task<UserSummaryResponse?> GetByIdAsync(string userId, CancellationToken cancellationToken = default);
    Task<(bool Success, string? UserId, IReadOnlyList<string> Errors)> CreateUserAsync(CreateUserRequest request, CancellationToken cancellationToken = default);
    Task<(bool Success, IReadOnlyList<string> Errors)> UpdateUserAsync(string userId, UpdateUserRequest request, CancellationToken cancellationToken = default);
    Task<(bool Success, IReadOnlyList<string> Errors)> ResetPasswordAsync(string userId, AdminResetPasswordRequest request, CancellationToken cancellationToken = default);
    Task<(bool Success, IReadOnlyList<string> Errors)> DeleteUserAsync(string userId, CancellationToken cancellationToken = default);
    Task<(bool Success, IReadOnlyList<string> Errors)> AssignRoleAsync(AssignRoleRequest request, CancellationToken cancellationToken = default);
    Task<(bool Success, IReadOnlyList<string> Errors)> RemoveRoleAsync(AssignRoleRequest request, CancellationToken cancellationToken = default);
    Task<(bool Success, IReadOnlyList<string> Errors)> ToggleActiveAsync(string userId, CancellationToken cancellationToken = default);
}
