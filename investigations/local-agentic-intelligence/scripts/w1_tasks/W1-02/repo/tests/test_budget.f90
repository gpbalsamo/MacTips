program test_budget
  use hydraulics, only: dp
  use column, only: drain_step
  use budget, only: storage
  implicit none
  real(dp) :: w(4) = [0.40_dp, 0.35_dp, 0.30_dp, 0.28_dp]
  real(dp) :: dz(4) = [0.07_dp, 0.21_dp, 0.72_dp, 1.89_dp]
  real(dp) :: s0, s1, drain, total_drain, total_in, resid
  real(dp), parameter :: dt = 1800.0_dp, infil = 1.0e-7_dp
  integer :: step
  s0 = storage(w, dz); total_drain = 0.0_dp; total_in = 0.0_dp
  do step = 1, 1000
    call drain_step(w, dz, infil, dt, drain)
    total_drain = total_drain + drain
    total_in = total_in + infil * dt
  end do
  s1 = storage(w, dz)
  resid = (s1 - s0) - (total_in - total_drain)
  write(*, '(a, es12.4, a, 4es24.16)') 'residual ', resid, ' w ', w
  if (abs(resid) <= 1.0e-12_dp) then
    write(*, '(a)') 'TEST PASS'
  else
    write(*, '(a)') 'TEST FAIL: water budget does not close'
    error stop 1
  end if
end program test_budget
