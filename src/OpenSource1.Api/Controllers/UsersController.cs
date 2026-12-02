/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using OpenSource1.Application.Features.Users;
using OpenSource1.Application.Features.Users.Dtos;
using OpenSource1.Application.Security;
using OpenSource1.Application.Services.Auth.Dtos;

namespace OpenSource1.Api.Controllers;

[ApiController]
[Route("api/users")]
[Authorize(Roles = ApplicationRoles.Administrator)]
public sealed class UsersController(IUserAdminService userAdminService) : ControllerBase
{
    /// <summary>Lista los usuarios del sistema con sus roles, con búsqueda y filtros opcionales.</summary>
    [HttpGet]
    [ProducesResponseType<IReadOnlyList<UserSummaryResponse>>(StatusCodes.Status200OK)]
    public async Task<ActionResult<IReadOnlyList<UserSummaryResponse>>> List(
        [FromQuery] string? search,
        [FromQuery] string? role,
        [FromQuery] bool? isActive,
        CancellationToken cancellationToken)
    {
        var users = await userAdminService.ListUsersAsync(search, role, isActive, cancellationToken);
        return Ok(users);
    }

    /// <summary>Obtiene un usuario por su Id.</summary>
    [HttpGet("{userId}")]
    [ProducesResponseType<UserSummaryResponse>(StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status404NotFound)]
    public async Task<ActionResult<UserSummaryResponse>> GetById(string userId, CancellationToken cancellationToken)
    {
        var user = await userAdminService.GetByIdAsync(userId, cancellationToken);
        return user is null ? NotFound() : Ok(user);
    }

    [HttpPost]
    [ProducesResponseType(StatusCodes.Status201Created)]
    [ProducesResponseType<AuthErrorResponse>(StatusCodes.Status400BadRequest)]
    public async Task<IActionResult> Create(CreateUserRequest request, CancellationToken cancellationToken)
    {
        var (success, userId, errors) = await userAdminService.CreateUserAsync(request, cancellationToken);
        if (!success)
            return BadRequest(new AuthErrorResponse("No se pudo crear el usuario.", errors));
        return CreatedAtAction(nameof(GetById), new { userId }, new { message = "Usuario creado." });
    }

    /// <summary>Actualiza el nombre completo de un usuario.</summary>
    [HttpPut("{userId}")]
    [ProducesResponseType(StatusCodes.Status204NoContent)]
    [ProducesResponseType<AuthErrorResponse>(StatusCodes.Status400BadRequest)]
    public async Task<IActionResult> Update(string userId, UpdateUserRequest request, CancellationToken cancellationToken)
    {
        var (success, errors) = await userAdminService.UpdateUserAsync(userId, request, cancellationToken);
        if (!success)
            return BadRequest(new AuthErrorResponse("No se pudo actualizar el usuario.", errors));
        return NoContent();
    }

    /// <summary>Restablece la contraseña de un usuario (acción administrativa).</summary>
    [HttpPost("{userId}/reset-password")]
    [ProducesResponseType(StatusCodes.Status204NoContent)]
    [ProducesResponseType<AuthErrorResponse>(StatusCodes.Status400BadRequest)]
    public async Task<IActionResult> ResetPassword(string userId, AdminResetPasswordRequest request, CancellationToken cancellationToken)
    {
        var (success, errors) = await userAdminService.ResetPasswordAsync(userId, request, cancellationToken);
        if (!success)
            return BadRequest(new AuthErrorResponse("No se pudo restablecer la contraseña.", errors));
        return NoContent();
    }

    /// <summary>Asigna un rol a un usuario.</summary>
    [HttpPost("assign-role")]
    [ProducesResponseType(StatusCodes.Status204NoContent)]
    [ProducesResponseType<AuthErrorResponse>(StatusCodes.Status400BadRequest)]
    public async Task<IActionResult> AssignRole(AssignRoleRequest request, CancellationToken cancellationToken)
    {
        var (success, errors) = await userAdminService.AssignRoleAsync(request, cancellationToken);
        if (!success)
            return BadRequest(new AuthErrorResponse("No se pudo asignar el rol.", errors));

        return NoContent();
    }

    /// <summary>Quita un rol de un usuario.</summary>
    [HttpPost("remove-role")]
    [ProducesResponseType(StatusCodes.Status204NoContent)]
    [ProducesResponseType<AuthErrorResponse>(StatusCodes.Status400BadRequest)]
    public async Task<IActionResult> RemoveRole(AssignRoleRequest request, CancellationToken cancellationToken)
    {
        var (success, errors) = await userAdminService.RemoveRoleAsync(request, cancellationToken);
        if (!success)
            return BadRequest(new AuthErrorResponse("No se pudo quitar el rol.", errors));

        return NoContent();
    }

    /// <summary>Activa o desactiva una cuenta de usuario.</summary>
    [HttpPost("{userId}/toggle-active")]
    [ProducesResponseType(StatusCodes.Status204NoContent)]
    [ProducesResponseType<AuthErrorResponse>(StatusCodes.Status400BadRequest)]
    public async Task<IActionResult> ToggleActive(string userId, CancellationToken cancellationToken)
    {
        var (success, errors) = await userAdminService.ToggleActiveAsync(userId, cancellationToken);
        if (!success)
            return BadRequest(new AuthErrorResponse("No se pudo cambiar el estado del usuario.", errors));

        return NoContent();
    }

    [HttpDelete("{userId}")]
    [ProducesResponseType(StatusCodes.Status204NoContent)]
    [ProducesResponseType<AuthErrorResponse>(StatusCodes.Status400BadRequest)]
    public async Task<IActionResult> Delete(string userId, CancellationToken cancellationToken)
    {
        var (success, errors) = await userAdminService.DeleteUserAsync(userId, cancellationToken);
        if (!success)
            return BadRequest(new AuthErrorResponse("No se pudo eliminar el usuario.", errors));
        return NoContent();
    }
}
