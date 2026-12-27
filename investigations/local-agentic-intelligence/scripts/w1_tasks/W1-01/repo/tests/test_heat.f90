program test_heat
  use constants, only: dp
  use heat_diffusion, only: steady_flux
  implicit none
  real(dp) :: dz(4) = [0.07_dp, 0.21_dp, 0.72_dp, 1.89_dp]
  real(dp) :: theta(4) = [0.30_dp, 0.25_dp, 0.20_dp, 0.50_dp]
  real(dp) :: g, ref
  ! reference: 4 layers in series, lambda = 0.25 + 1.35*min(theta/0.45, 1)
  ref = (285.0_dp - 280.0_dp) / (0.07_dp/(0.25_dp+1.35_dp*0.30_dp/0.45_dp) + &
        0.21_dp/(0.25_dp+1.35_dp*0.25_dp/0.45_dp) + 0.72_dp/(0.25_dp+1.35_dp*0.20_dp/0.45_dp) + &
        1.89_dp/1.60_dp)
  g = steady_flux(dz, theta, 285.0_dp, 280.0_dp)
  write(*, '(a, es24.16)') 'flux ', g
  if (abs(g - ref) <= 1.0e-12_dp * abs(ref)) then
    write(*, '(a)') 'TEST PASS'
  else
    write(*, '(a, es24.16)') 'TEST FAIL, expected ', ref
    error stop 1
  end if
end program test_heat
