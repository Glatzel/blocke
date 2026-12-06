use core::marker::PhantomData;
#[cfg(feature = "async")]
mod impl_async;
#[cfg(not(feature = "async"))]
mod impl_sync;
#[cfg(not(feature = "async"))]
use embedded_hal::delay::DelayNs;
#[cfg(not(feature = "async"))]
use embedded_hal::i2c::I2c;
#[cfg(feature = "async")]
use embedded_hal_async::delay::DelayNs;
#[cfg(feature = "async")]
use embedded_hal_async::i2c::I2c;

use crate::primitives::Address;
const RESPONSE_LEN: usize = 6;
/// Driver for SHT4x sensors.
#[derive(Debug, PartialEq, Eq, Hash)]
pub struct Sht4x<I, D> {
    i2c: I,
    address: Address,
    // If we want to globally define the delay type for this struct, we have to
    // consume the type parameter.
    _delay: PhantomData<D>,
}

impl<I, D> Sht4x<I, D>
where
    I: I2c,
    D: DelayNs,
{
    /// Creates a new driver instance using the given I2C bus. It configures the
    /// default I2C address 0x44 used by most family members.
    pub const fn new(i2c: I) -> Self { Self::new_with_address(i2c, Address::Address0x44) }

    /// Creates a new driver instance using the given I2C bus and address. This
    /// constructor allows to instantiate the driver for the SHT40-BD1B
    /// which uses the non-default I2C address 0x45.
    pub const fn new_with_address(i2c: I, address: Address) -> Self {
        Self {
            i2c,
            address,
            _delay: PhantomData,
        }
    }

    /// Destroys the driver and returns the used I2C bus.
    pub fn destroy(self) -> I { self.i2c }
}

#[cfg(test)]
mod tests {
    extern crate std;

    use std::collections::VecDeque;
    use std::vec::Vec;

    use embedded_hal::i2c::{Error, ErrorKind, ErrorType, Operation};

    use super::*;
    use crate::{HeatingDuration, HeatingPower, Precision, Sht4xError};

    #[derive(Debug, Clone, Copy, Eq, PartialEq)]
    struct MockI2cError(ErrorKind);

    impl Error for MockI2cError {
        fn kind(&self) -> ErrorKind { self.0 }
    }

    #[derive(Debug, Default)]
    struct MockI2c {
        writes: Vec<(u8, Vec<u8>)>,
        responses: VecDeque<[u8; RESPONSE_LEN]>,
    }

    impl ErrorType for MockI2c {
        type Error = MockI2cError;
    }

    #[cfg(not(feature = "async"))]
    impl embedded_hal::i2c::I2c for MockI2c {
        fn transaction(
            &mut self,
            address: u8,
            operations: &mut [Operation<'_>],
        ) -> Result<(), Self::Error> {
            for op in operations {
                match op {
                    Operation::Write(bytes) => self.writes.push((address, bytes.to_vec())),
                    Operation::Read(buf) => {
                        let resp = self
                            .responses
                            .pop_front()
                            .ok_or(MockI2cError(ErrorKind::Other))?;
                        buf.copy_from_slice(&resp);
                    }
                }
            }
            Ok(())
        }
    }

    #[cfg(feature = "async")]
    impl embedded_hal_async::i2c::I2c for MockI2c {
        async fn transaction(
            &mut self,
            address: u8,
            operations: &mut [Operation<'_>],
        ) -> Result<(), Self::Error> {
            for op in operations {
                match op {
                    Operation::Write(bytes) => self.writes.push((address, bytes.to_vec())),
                    Operation::Read(buf) => {
                        let resp = self
                            .responses
                            .pop_front()
                            .ok_or(MockI2cError(ErrorKind::Other))?;
                        buf.copy_from_slice(&resp);
                    }
                }
            }
            Ok(())
        }
    }

    #[derive(Debug, Default)]
    struct MockDelay {
        delays_ms: Vec<u32>,
    }

    #[cfg(not(feature = "async"))]
    impl embedded_hal::delay::DelayNs for MockDelay {
        fn delay_ns(&mut self, ns: u32) { self.delays_ms.push(ns / 1_000_000); }

        fn delay_us(&mut self, us: u32) { self.delays_ms.push(us / 1_000); }

        fn delay_ms(&mut self, ms: u32) { self.delays_ms.push(ms); }
    }

    #[cfg(feature = "async")]
    impl embedded_hal_async::delay::DelayNs for MockDelay {
        async fn delay_ns(&mut self, ns: u32) { self.delays_ms.push(ns / 1_000_000); }

        async fn delay_us(&mut self, us: u32) { self.delays_ms.push(us / 1_000); }

        async fn delay_ms(&mut self, ms: u32) { self.delays_ms.push(ms); }
    }

    const fn sensirion_crc8(bytes: [u8; 2]) -> u8 {
        let mut crc = 0xFFu8;
        let mut idx = 0;
        while idx < 2 {
            crc ^= bytes[idx];
            let mut bit = 0;
            while bit < 8 {
                if (crc & 0x80) != 0 {
                    crc = (crc << 1) ^ 0x31;
                } else {
                    crc <<= 1;
                }
                bit += 1;
            }
            idx += 1;
        }
        crc
    }

    const fn frame_from_words(w1: u16, w2: u16) -> [u8; RESPONSE_LEN] {
        let b1 = w1.to_be_bytes();
        let b2 = w2.to_be_bytes();
        [
            b1[0],
            b1[1],
            sensirion_crc8(b1),
            b2[0],
            b2[1],
            sensirion_crc8(b2),
        ]
    }

    #[cfg(feature = "async")]
    fn block_on<F>(fut: F) -> F::Output
    where
        F: core::future::Future,
    {
        use core::pin::pin;
        use core::task::{Context, Poll, RawWaker, RawWakerVTable, Waker};

        const VTABLE: RawWakerVTable = RawWakerVTable::new(
            |_| RawWaker::new(core::ptr::null(), &VTABLE),
            |_| {},
            |_| {},
            |_| {},
        );
        let waker = unsafe { Waker::from_raw(RawWaker::new(core::ptr::null(), &VTABLE)) };
        let mut cx = Context::from_waker(&waker);
        let mut fut = pin!(fut);
        loop {
            if let Poll::Ready(out) = fut.as_mut().poll(&mut cx) {
                return out;
            }
        }
    }

    #[cfg(not(feature = "async"))]
    #[test]
    fn sht4x_sync_measure_heat_serial_reset_and_crc() {
        let mut i2c = MockI2c::default();
        i2c.responses.push_back(frame_from_words(0x0000, 0xFFFF));
        i2c.responses.push_back(frame_from_words(0xFFFF, 0x0000));
        i2c.responses.push_back(frame_from_words(0x1234, 0x5678));
        i2c.responses.push_back([0, 0, 0, 0, 0, 0]); // bad CRC

        let mut delay = MockDelay::default();
        let mut sht = Sht4x::new(i2c);

        let m1 = sht.measure(Precision::High, &mut delay).unwrap();
        assert_eq!(m1.temperature_celsius().to_num::<i32>(), -45);
        assert_eq!(m1.humidity_percent().to_num::<i32>(), 119);

        let m2 = sht
            .heat_and_measure(HeatingPower::Low, HeatingDuration::Short, &mut delay)
            .unwrap();
        assert_eq!(m2.temperature_celsius().to_num::<i32>(), 130);
        assert_eq!(m2.humidity_percent().to_num::<i32>(), -6);

        let serial = sht.serial_number(&mut delay).unwrap();
        assert_eq!(serial, 0x1234_5678);

        assert_eq!(
            sht.measure(Precision::Low, &mut delay),
            Err(Sht4xError::Crc)
        );
        sht.soft_reset(&mut delay).unwrap();

        let i2c = sht.destroy();
        assert_eq!(
            i2c.writes,
            std::vec![
                (0x44, std::vec![0xFD]),
                (0x44, std::vec![0x15]),
                (0x44, std::vec![0x94]),
                (0x44, std::vec![0xE0]),
                (0x44, std::vec![0x89]),
            ]
        );
        assert_eq!(delay.delays_ms, std::vec![9, 110, 1, 2, 1]);
    }

    #[cfg(feature = "async")]
    #[test]
    fn sht4x_async_measure_and_serial() {
        block_on(async {
            let mut i2c = MockI2c::default();
            i2c.responses.push_back(frame_from_words(0x0000, 0xFFFF));
            i2c.responses.push_back(frame_from_words(0xCAFE, 0xBABE));

            let mut delay = MockDelay::default();
            let mut sht = Sht4x::new_with_address(i2c, Address::Address0x45);

            let m = sht.measure(Precision::Medium, &mut delay).await.unwrap();
            assert_eq!(m.temperature_celsius().to_num::<i32>(), -45);
            let serial = sht.serial_number(&mut delay).await.unwrap();
            assert_eq!(serial, 0xCAFE_BABE);
            sht.soft_reset(&mut delay).await.unwrap();

            let i2c = sht.destroy();
            assert_eq!(
                i2c.writes,
                std::vec![
                    (0x45, std::vec![0xF6]),
                    (0x45, std::vec![0x94]),
                    (0x45, std::vec![0x89]),
                ]
            );
        });
    }
}
