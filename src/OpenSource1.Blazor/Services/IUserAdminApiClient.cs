/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Features.Users.Dtos;

namespace OpenSource1.Blazor.Services;

public interface IUserAdminApiClient
{
    Task<(IReadOnlyList<UserSummaryResponse>? Users, string? Error)> ListUsersAsync(
        string? search = null, string? role = null, bool? isActive = null, CancellationToken cancellationToken = default);
    Task<(UserSummaryResponse? User, string? Error)> GetByIdAsync(string userId, CancellationToken cancellationToken = default);
    Task<(bool Success, string? Error)> CreateAsync(string email, string fullName, string password, CancellationToken cancellationToken = default);
    Task<(bool Success, string? Error)> UpdateAsync(string userId, string fullName, CancellationToken cancellationToken = default);
    Task<(bool Success, string? Error)> ResetPasswordAsync(string userId, string newPassword, CancellationToken cancellationToken = default);
    Task<(bool Success, string? Error)> DeleteAsync(string userId, CancellationToken cancellationToken = default);
    Task<(bool Success, string? Error)> AssignRoleAsync(string userId, string role, CancellationToken cancellationToken = default);
    Task<(bool Success, string? Error)> RemoveRoleAsync(string userId, string role, CancellationToken cancellationToken = default);
    Task<(bool Success, string? Error)> ToggleActiveAsync(string userId, CancellationToken cancellationToken = default);
}
